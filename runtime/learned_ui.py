#!/data/data/com.termux/files/usr/bin/python
"""Local visual templates and state-based, non-destructive fixture recipes."""
import json,time,sys,pathlib,fcntl,math,base64
import local_vision as lv
import ui_agent as u
import vision_agent as v
BASE=u.BASE
def make_template(img,rect):
    w,h,p=img
    l,t,r,b=rect
    if not 0<=l<r<=1 or not 0<=t<b<=1:raise ValueError("Invalid ROI")
    x,y,rr,bb=int(l*w),int(t*h),int(r*w),int(b*h)
    tw,th=rr-x,bb-y
    if tw<12 or th<8:raise ValueError("Template too small")
    points=[]
    for j in range(0,th,2):
        for i in range(0,tw,2):
            k=((y+j)*w+x+i)*3
            points.append([i,j,*p[k:k+3]])
    if len(points)>12000:raise ValueError("Template too large")
    if max(sum(q[2:])/3 for q in points)-min(sum(q[2:])/3 for q in points)<35:raise ValueError("Low contrast")
    return {"size":[w,h],"box":[x,y,tw,th],"points":points}
def locate(img,template,radius=8):
    w,h,p=img
    if [w,h]!=template["size"]:return {"status":"GEOMETRY_CHANGED"}
    if not 0<=radius<=12:raise ValueError("Search radius")
    x,y,tw,th=template["box"];points=template["points"];scores=[]
    for dy in range(-radius,radius+1):
        for dx in range(-radius,radius+1):
            xx,yy=x+dx,y+dy
            if xx<0 or yy<0 or xx+tw>w or yy+th>h:continue
            error=0
            for i,j,r,g,b in points:
                k=((yy+j)*w+xx+i)*3
                error+=abs(p[k]-r)+abs(p[k+1]-g)+abs(p[k+2]-b)
            scores.append((error/(3*len(points)),dx,dy))
    if not scores:return {"status":"NOT_FOUND"}
    scores.sort();score,dx,dy=scores[0]
    rival=next((q for q in scores[1:] if max(abs(q[1]-dx),abs(q[2]-dy))>=4),None)
    if score>12:return {"status":"NOT_FOUND","error":round(score,2)}
    if rival and rival[0]-score<2:return {"status":"AMBIGUOUS","error":round(score,2)}
    return {"status":"MATCH","error":round(score,2),"center_normalized":[round((x+dx+tw/2)/w,5),round((y+dy+th/2)/h,5)]}
def read_frame():
    f,d,raw=v.capture("com.mobilemcp.pro")
    return f,lv.decode(raw)
def state_recipe(agent):
    """One action at most, only in the test lab; never replay a fixed coordinate sequence."""
    if agent.pkg!="com.mobilemcp.pro":raise ValueError("Fixture only")
    f=agent.observe(True)
    def has(state,label):return any(n.get("text")==label for n in state.get("nodes",[]))
    if not has(f,"POCO TEST LAB"):raise RuntimeError("Not fixture")
    if has(f,"POCO_CLICK_OK"):return {"status":"ALREADY_DONE","actions":0}
    if not has(f,"POCO_READY"):raise RuntimeError("Unexpected state")
    node=agent.select("POCO_TEST_BUTTON")
    agent.act("click",node)
    for _ in range(5):
        f=agent.observe(True)
        if has(f,"POCO_CLICK_OK"):return {"status":"PASS","actions":1}
        time.sleep(.2)
    return {"status":"UNVERIFIED","actions":1,"retry":False}
def test():
    # Synthetic distinct target, shifted by 4 pixels; blank negative.
    w=h=48
    def synth(shift):
        p=bytearray(w*h*3)
        if shift is not None:
            for j in range(10,26):
                for i in range(10,30):
                    q=((j+shift)*w+i+shift)*3
                    val=255 if ((i*13+j*7)%17)<8 else 55
                    p[q:q+3]=bytes([val,255-val,val])
        return w,h,bytes(p)
    ref=synth(0);t=make_template(ref,(10/48,10/48,30/48,26/48))
    assert locate(ref,t)["status"]=="MATCH"
    assert locate(synth(4),t)["status"]=="MATCH"
    assert locate(synth(None),t)["status"]=="NOT_FOUND"
    assert locate((2,2,bytes(12)),t)["status"]=="GEOMETRY_CHANGED"
    print(json.dumps({"status":"PASS","checks":4,"scope":"synthetic template tests"}))
def fixture():
    ref=lv.decode((BASE/"vision-fixture.jpg").read_bytes())
    # Reviewed fixture screenshot: text of the known test button.
    templ=make_template(ref,(.30,.201,.70,.222))
    p=BASE/"fixture-template.json";p.write_text(json.dumps(templ));p.chmod(0o600)
    f,img=read_frame()
    t=time.monotonic();result=locate(img,templ)
    print(json.dumps({"visual_match":result,"ms":round((time.monotonic()-t)*1000)},ensure_ascii=False),flush=True)
    if result["status"]!="MATCH":return
    a=u.Agent("com.mobilemcp.pro")
    print(json.dumps({"recipe_first":state_recipe(a)},ensure_ascii=False),flush=True)
    print(json.dumps({"recipe_second":state_recipe(a)},ensure_ascii=False),flush=True)
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:test()
    elif sys.argv[1:]==["--fixture"]:
        with open(BASE/"workflow.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            fixture()
    else:sys.exit("Use --selftest or --fixture")
