#!/data/data/com.termux/files/usr/bin/python
"""Request-scoped capture and read-only wait. No autonomous ad engagement."""
import ui_agent as u, time, json, sys, base64, hashlib, os, fcntl
RETRY_CAPTURE={"Screenshot timeout","Window screenshot unavailable (code 1)","Window screenshot unavailable (code 3)","Screen changed; observe again","Window geometry changed; observe again"}
def capture(pkg,call=u.invoke,sleep=time.sleep):
    # Read-only recovery, one retry, same verified window and geometry.
    # Never retry protected content, transport timeouts or uncertain actions.
    first=None
    for attempt in range(2):
        f=call("observe",{"package":pkg,"include_text":False})
        if f.get("package")!=pkg or not f.get("snapshot"):raise RuntimeError("Window not verified")
        if f.get("sensitive_fields_omitted") or f.get("truncated"):raise RuntimeError("Sensitive or incomplete window")
        g=f.get("geometry",{});b=g.get("window_bounds",[]);size=g.get("display_size",[])
        if not(g.get("window_bounds_verified") and g.get("display_id")==0 and len(b)==4 and len(size)==2 and 0<=b[0]<b[2]<=size[0] and 0<=b[1]<b[3]<=size[1]):raise RuntimeError("Capture geometry unverified")
        key=(f["window"],g)
        if first is not None and key!=first:raise RuntimeError("Capture window changed; stopped")
        first=key
        try:d=call("window-shot",{"package":pkg,"snapshot":f["snapshot"]})
        except RuntimeError as err:
            if attempt or str(err) not in RETRY_CAPTURE:raise
            sleep(.35 if str(err)=="Window screenshot unavailable (code 3)" else .8);continue
        image=base64.b64decode(d["image"],validate=True)
        if not image.startswith(b"\xff\xd8") or not 0<len(image)<=1400000:raise RuntimeError("Invalid JPEG")
        return f,d,image
    raise RuntimeError("Capture recovery exhausted")
def save_capture(pkg):
    t=time.monotonic();f,d,image=capture(pkg)
    p=u.BASE/"last-ui-window.jpg";tmp=p.with_suffix(".tmp")
    tmp.write_bytes(image);tmp.chmod(0o600);os.replace(tmp,p)
    return {"package":pkg,"snapshot":f["snapshot"],"width":d["width"],"height":d["height"],"sha256":hashlib.sha256(image).hexdigest(),"path":str(p),"ms":round((time.monotonic()-t)*1000)}
def wait_label(pkg,label,seconds=8,call=u.invoke,sleep=time.sleep):
    import math
    from agent_gateway import owner_duration,owner_count
    ceiling=os.environ.get("POCO_MAX_LABEL_WAIT_SECONDS")
    if not isinstance(seconds,(int,float)) or isinstance(seconds,bool) or not math.isfinite(seconds) or seconds<=0 or (ceiling is not None and seconds>owner_duration("MAX_LABEL_WAIT_SECONDS",seconds)):raise ValueError("Wait budget")
    cap=owner_count("MAX_LABEL_WAIT_CHECKS")
    start=time.monotonic();end=start+seconds;checks=0
    while time.monotonic()<end and (cap is None or checks<cap):
        f=call("observe",{"package":pkg,"include_text":True});checks+=1
        if f.get("package")!=pkg:raise RuntimeError("App changed")
        m=[n for n in f.get("nodes",[]) if any(str(n.get(k,"")).strip().casefold()==label.strip().casefold() for k in ("text","description","hint"))]
        if len(m)==1:return {"status":"FOUND","snapshot":f["snapshot"],"node":m[0]["id"],"checks":checks,"ms":round((time.monotonic()-start)*1000)}
        if len(m)>1:return {"status":"AMBIGUOUS","checks":checks}
        sleep(min(.5,max(0,end-time.monotonic())))
    return {"status":"TIMEOUT","checks":checks}
def selftest():
    n=0
    def fake(a,p):
        nonlocal n;n+=1
        return {"package":"test.app","snapshot":"s","nodes":[{"id":"n1","text":"Done"}] if n==2 else []}
    assert wait_label("test.app","Done",2,fake,lambda _:None)["checks"]==2
    n=0;assert wait_label("test.app","Done",31,fake,lambda _:None)["checks"]==2
    from unittest.mock import patch
    with patch.dict(os.environ,{"POCO_MAX_LABEL_WAIT_SECONDS":"30"}):
        try:wait_label("test.app","Done",31,fake);assert False
        except ValueError:pass
    def changed(a,p):return {"package":"other.app"}
    try:wait_label("test.app","Done",1,changed);assert False
    except RuntimeError:pass
    g={"window_bounds_verified":True,"display_id":0,"window_bounds":[0,0,100,200],"display_size":[100,200]}
    class CaptureMock:
        def __init__(self,error,changed=False):self.error=error;self.changed=changed;self.shots=0
        def __call__(self,action,p):
            if action=="observe":return {"package":"test.app","snapshot":"s","window":2 if self.changed and self.shots else 1,"geometry":g}
            self.shots+=1
            if self.shots==1:raise RuntimeError(self.error)
            return {"image":base64.b64encode(b"\xff\xd8x").decode()}
    c=CaptureMock("Window screenshot unavailable (code 1)");assert capture("test.app",c,lambda _:None)[2]==b"\xff\xd8x" and c.shots==2
    c=CaptureMock("Screenshot timeout");assert capture("test.app",c,lambda _:None)[2]==b"\xff\xd8x" and c.shots==2
    for c in (CaptureMock("Screenshot timeout",True),CaptureMock("Window screenshot unavailable (code 6)"),CaptureMock("Transport timeout; outcome uncertain"),CaptureMock("Window screenshot unavailable (code 1)",True)):
        try:capture("test.app",c,lambda _:None);assert False
        except RuntimeError:assert c.shots==1
    print(json.dumps({"status":"PASS","checks":9,"mock":True}))
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest();sys.exit(0)
    with open(u.BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if len(sys.argv)==3 and sys.argv[1]=="capture":print(json.dumps(save_capture(sys.argv[2])))
        elif len(sys.argv)==5 and sys.argv[1]=="wait":print(json.dumps(wait_label(sys.argv[2],sys.argv[3],float(sys.argv[4]))))
        else:sys.exit("capture PACKAGE | wait PACKAGE LABEL SECONDS")
