"""Request-scoped multimodal executor. Visual gestures validated on fixture only."""
import ui_agent as u,universal_runtime as rt,vision_agent as v,local_vision as lv,avf_vision_v2 as avf
import native_vision as nv
import base64
import graph_runner as gr,workflow,json,time,fcntl,sys,hashlib,unicodedata
BASE=u.BASE
FIXTURE="com.mobilemcp.pro"
def normalized(s):
    return " ".join(unicodedata.normalize("NFC",str(s)).casefold().split())
def labels(f):
    return {normalized(n.get(k,"")) for n in f.get("nodes",[]) for k in ("text","description") if n.get(k)}
def wait_job(uid,seconds=15):
    end=time.monotonic()+seconds
    while time.monotonic()<end:
        d=avf.status(uid)
        if d["status"]=="PASS":return d
        if d["status"] not in {"QUEUED","UNCERTAIN"}:raise RuntimeError("Vision job "+d["status"])
        time.sleep(.25)
    raise RuntimeError("Vision result not available; no action")
def worker_ready():
    d=json.loads((avf.ROOT/"session.json").read_text())
    return d.get("state")=="READY" and d.get("protocol")==2 and 0<=time.time()-d["started"]<850
def intersect(a,b):
    return max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
def align(f,receipt):
    """Spatial overlap, not simply words occurring somewhere in the tree."""
    pairs=[]
    for word in receipt.get("words",[]):
        b=word["bounds"];area=(b[2]-b[0])*(b[3]-b[1])
        if area<=0:continue
        found=[n for n in f.get("nodes",[]) if n.get("bounds") and intersect(b,n["bounds"])/area>=.7 and normalized(word["text"]) in {normalized(n.get("text","")),normalized(n.get("description",""))}]
        if len(found)==1:pairs.append({"node":found[0]["id"],"confidence":word["confidence"]})
    return pairs
def settled_fixture(a):
    prev=None
    for _ in range(16):
        f=a.observe(True)
        if a.pkg!=FIXTURE or "poco test lab" not in labels(f):raise RuntimeError("Fixture not verified")
        g=f.get("geometry",{})
        valid=g.get("window_bounds_verified") and g.get("display_id")==0 and g.get("window_bounds")==[0,0,1268,2756] and g.get("root_bounds")==[0,0,1268,2756]
        key=(f["window"],g)
        if valid and key==prev:return f
        prev=key if valid else None
        time.sleep(.2)
    raise RuntimeError("Fixture geometry not stable")
_last_shot=0.0
def frame(a,c):
    global _last_shot
    f=settled_fixture(a)
    time.sleep(max(0,.55-(time.monotonic()-_last_shot)))
    try:
        try:observed,d,raw=v.capture(a.pkg,c)
        except RuntimeError as stale:
            if str(stale) not in {"Window geometry changed; observe again","Screen changed; observe again"}:raise
            f=settled_fixture(a)
            observed,d,raw=v.capture(a.pkg,c)
    except RuntimeError as e:
        if str(e) not in {"Screenshot timeout","Window screenshot unavailable","Screenshot failed"}:raise
        # The legacy full-display capture is allowed only inside the controlled test lab.
        if a.pkg!=FIXTURE or "poco test lab" not in labels(a.observe(True)):raise
        time.sleep(.65)
        d=workflow.call("screenshot",{"quality":65})
        raw=base64.b64decode(d["image"],validate=True)
        observed=a.observe(False)
        f=a.observe(True)
        if "poco test lab" not in labels(f):raise RuntimeError("Fixture changed")
        observed=f
    _last_shot=time.monotonic()
    if (d["width"],d["height"])!=(1268,2756):raise RuntimeError("Unknown geometry")
    return f,observed,raw
def button_ocr(raw,b):
    # Read the center of the verified fixture button as one line, normalizing light text on gray.
    import struct,zlib,subprocess,os
    w,h,rgb=lv.decode(raw,1);l,t,r,d=b
    l+=int((r-l)*.20);r-=int((r-l)*.20)
    t+=int((d-t)*.22);d-=int((d-t)*.22)
    if not (0<=l<r<=w and 0<=t<d<=h):raise RuntimeError("Invalid crop")
    rows=[]
    for y in range(t,d):
        row=bytearray()
        for x in range(l,r):
            k=(y*w+x)*3
            row.append(0 if sum(rgb[k:k+3])>=480 else 255)
        rows.append(b"\0"+bytes(row))
    def chunk(k,v):return struct.pack(">I",len(v))+k+v+struct.pack(">I",zlib.crc32(k+v)&0xffffffff)
    png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",r-l,d-t,8,0,0,0,0))+chunk(b"IDAT",zlib.compress(b"".join(rows)))+chunk(b"IEND",b"")
    p=subprocess.run(["tesseract","stdin","stdout","--tessdata-dir",str(BASE/"native-tessdata"),"-l","eng","--psm","7"],input=png,capture_output=True,timeout=8,env=dict(os.environ,OMP_THREAD_LIMIT="2"))
    if p.returncode:raise RuntimeError("Button OCR failed")
    return p.stdout.decode("utf-8").strip()=="POCO_TEST_BUTTON"
def one_visual_click(a,c):
    f=a.observe(True)
    if "poco test lab" not in labels(f):raise RuntimeError("Fixture absent")
    if "poco_click_ok" in labels(f):return {"status":"ALREADY_DONE","actions":0}
    if not ({"poco_ready","poco_long_ok"} & labels(f)):raise RuntimeError("Unknown fixture state")
    f,_,before=frame(a,c)
    ref=(BASE/"vision-fixture.jpg").read_bytes()
    r=nv.match(ref,before,[.30,.201,.70,.222],1268,2756)
    targets=[n for n in f["nodes"] if n.get("text")=="POCO_TEST_BUTTON" and n.get("clickable")]
    if len(targets)!=1:raise RuntimeError("Fixture target ambiguous")
    tb=targets[0]["bounds"]
    method="template"
    if r.get("match_status")=="MATCH" and r.get("score",0)>=.85:
        b=r["bounds"];x=(b[0]+b[2])/2;y=(b[1]+b[3])/2
        if not(tb[0]<=x<tb[2] and tb[1]<=y<tb[3]):method="ocr"
    else:method="ocr"
    if method=="ocr":
        o=nv.ocr(before,lang="eng")
        hits=[w for w in o["words"] if normalized(w["text"])=="poco_test_button" and w["confidence"]>=65 and intersect(w["bounds"],tb)==(w["bounds"][2]-w["bounds"][0])*(w["bounds"][3]-w["bounds"][1])]
        if len(hits)==1:
            b=hits[0]["bounds"];x=(b[0]+b[2])/2;y=(b[1]+b[3])/2
        elif not hits and button_ocr(before,tb):
            method="cropped_ocr";x=(tb[0]+tb[2])/2;y=(tb[1]+tb[3])/2
        else:raise RuntimeError("Visual target not unique")
    roi=(tb[0]/1268,tb[1]/2756,tb[2]/1268,tb[3]/2756)
    # Re-read current frame, rather than acting on the snapshot that preceded OCR.
    fresh,observed,raw=frame(a,c)
    if not ({"poco_ready","poco_long_ok"} & labels(fresh)):raise RuntimeError("Goal state changed")
    if not lv.compare(lv.decode(before),lv.decode(raw),roi)["stable"]:raise RuntimeError("Target region changed")
    matches=[n for n in fresh["nodes"] if n.get("text")=="POCO_TEST_BUTTON" and n.get("clickable") and n["bounds"][0]<=x<n["bounds"][2] and n["bounds"][1]<=y<n["bounds"][3]]
    if len(matches)!=1:raise RuntimeError("Visual/semantic target disagree")
    c("act",{"package":FIXTURE,"snapshot":observed["snapshot"],"action":"tap_xy","effect":"navigate","x":x,"y":y})
    for _ in range(5):
        time.sleep(.2);after,_,image=frame(a,c)
        if "poco_click_ok" in labels(after):break
    else:return {"status":"UNVERIFIED","actions":1}
    # Independent readback via OCR on a new image, after semantic verification.
    o=nv.ocr(image,lang="eng")
    verified=any(normalized(w["text"])=="poco_click_ok" for w in o["words"])
    return {"status":"PASS" if verified else "UNVERIFIED","actions":1,"visual_score":r.get("score"),"visual_method":method,"semantic_verified":True,"ocr_verified":verified,"spatial_matches":len(align(after,o)),"backend":"termux","match_ms":r.get("elapsed_ms"),"ocr_ms":o.get("elapsed_ms")}
def selftest():
    assert intersect([0,0,10,10],[5,5,15,15])==25
    f={"nodes":[{"id":"n1","text":"Done","bounds":[0,0,20,20]},{"id":"n2","text":"Done","bounds":[40,0,60,20]}]}
    r={"words":[{"text":"DONE","bounds":[2,2,12,12],"confidence":90}]}
    assert align(f,r)==[{"node":"n1","confidence":90}]
    r["words"][0]["bounds"]=[25,0,35,10];assert align(f,r)==[]
    assert normalized("  MÁY   TÍNH ")=="máy tính"
    print(json.dumps({"status":"PASS","checks":4,"mock":True}))
def suite():
    # Native backend does not require a Linux VM or shared-file queue.
    results=[]
    def test(name,fn):
        t=time.monotonic()
        try:
            d=fn()
            ok=d.get("status") in {"PASS","ALREADY_DONE"}
            row={"test":name,"status":"PASS" if ok else "FAIL","details":d}
        except Exception as e:row={"test":name,"status":"FAIL","reason":str(e)[:180]}
        row["ms"]=round((time.monotonic()-t)*1000);results.append(row);print(json.dumps(row),flush=True)
        return row["status"]=="PASS"
    workflow.call("open-fixture");time.sleep(.6)
    with rt.Session() as s:
        a=u.Agent(FIXTURE,s.call)
        def setup():
            f=settled_fixture(a)
            if "poco test lab" not in labels(f):raise RuntimeError("Fixture absent")
            if "poco_click_ok" in labels(f):
                a.act("long_click",a.select("POCO_TEST_BUTTON"))
                time.sleep(.3);f=a.observe(True)
            if not ({"poco_ready","poco_long_ok"} & labels(f)):raise RuntimeError("Fixture setup not verified")
            return {"status":"PASS"}
        def visual():
            d=one_visual_click(a,s.call)
            if d.get("actions")!=1 or not d.get("ocr_verified"):raise RuntimeError("New visual action not verified")
            return d
        if test("fixture_setup",setup) and test("visual_action_and_ocr_readback",visual):
            test("goal_skip",lambda:one_visual_click(a,s.call))
        g=json.loads((BASE/"recipes/settings-graph.json").read_text())
        def route():
            a=rt.open_app(g["package"],s.call)
            return gr.run(g,a,"about")
        test("stored_navigation",route)
        test("stored_goal_skip",route)
    rt.receipt(results)
    print(json.dumps({"total":len(results),"pass":sum(x["status"]=="PASS" for x in results),"no_send_delete_or_purchase":True}),flush=True)
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest()
    elif sys.argv[1:]==["--suite"]:
        with open(BASE/"workflow.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);suite()
    else:sys.exit("Use --selftest or --suite")
