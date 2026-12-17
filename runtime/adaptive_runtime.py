"""Stable observations and verified navigation. No destructive actions."""
import ui_agent as u,universal_runtime as r,recipe_runner as rr
import time,json,fcntl,sys
class OrderedPageSearch:
    """Semantic scroll planning for an ordered collection, independent of UI backend.
    Supply recognized catalog anchors; do not use animated full-frame hashes as page identity.
    """
    def __init__(self,target,*,direction=1,min_anchors=3):
        self.target=target;self.direction=direction;self.min_anchors=min_anchors
        self.previous=();self.repeats=0;self.visited=set()
    def next(self,labels,frame_key=None):
        page=tuple(sorted(set(labels)))
        self.repeats=self.repeats+1 if page and page==self.previous else 0
        self.previous=page;desired=self.direction
        inside=len(page)>=self.min_anchors and page[0]<=self.target<=page[-1]
        if len(page)>=self.min_anchors:
            if self.target<page[0]:desired=-1
            elif self.target>page[-1]:desired=1
        if self.repeats>=2:desired=-self.direction;self.repeats=0
        if desired!=self.direction:self.visited.clear()
        self.direction=desired
        key=(page,desired) if len(page)>=self.min_anchors else (frame_key,desired)
        if key in self.visited:inside=True
        self.visited.add(key)
        return {"page":page,"direction":desired,"small_step":inside}

def wait_transition(observe,destination,*,timeout,source=None,retry=None,retry_after=8,recovery_time=12,sleep=time.sleep,clock=time.monotonic):
    """Observe before retrying a caller-designated repeatable navigation action.
    No retry is inferred for an arbitrary action; destination is checked first.
    """
    end=clock()+timeout;retry_at=clock()+retry_after;retried=False;last=None
    while clock()<end:
        last=observe()
        if destination(last):return last
        if retry is not None and not retried and clock()>=retry_at and source is not None and source(last):
            retry(last);retried=True;end=max(end,clock()+recovery_time)
        sleep(.2)
    return None

def key(f):
    g=f.get("geometry",{})
    return (f["window"],json.dumps(g,sort_keys=True),tuple((n.get("class"),tuple(n.get("bounds",[])),n.get("text"),n.get("description")) for n in f["nodes"] if n.get("clickable")))
def stable(a,attempts=10):
    prev=None
    for _ in range(attempts):
        f=a.observe(True); k=key(f)
        if k==prev:return f
        prev=k;time.sleep(.2)
    raise RuntimeError("Window not stable")
def await_control(a,source,target,timeout=3):
    """Re-ground a reviewed semantic action on fresh observations.
    Never retry a dispatch; tolerate only read-only transition states.
    The caller supplies the source-state and exact intended control predicates.
    """
    if isinstance(timeout,bool) or not isinstance(timeout,(int,float)) or not __import__("math").isfinite(timeout) or timeout<=0:raise ValueError("Control wait budget")
    deadline=time.monotonic()+timeout;previous=None
    while time.monotonic()<deadline:
        f=a.observe(True)
        if f.get("package")!=a.pkg or f.get("sensitive_fields_omitted") or f.get("truncated"):raise RuntimeError("Unsafe observation")
        if r.geometry_valid(f) and source(f):
            hits=[n for n in f["nodes"] if n.get("enabled",True) and n.get("clickable") and not n.get("editable") and not n.get("checkable") and target(n)]
            if len(hits)>1:raise RuntimeError("Control ambiguous; no dispatch")
            if len(hits)==1:
                n=hits[0];g=f["geometry"];b=n.get("bounds",[]);w=g["window_bounds"]
                if len(b)!=4 or not(w[0]<=b[0]<b[2]<=w[2] and w[1]<=b[1]<b[3]<=w[3]):raise RuntimeError("Control geometry invalid")
                identity=(f["window"],g,n.get("view_id"),n.get("class"),n.get("text"),n.get("description"),b)
                if identity==previous:return f,n
                previous=identity
            else:previous=None
        else:previous=None
        time.sleep(.06)
    raise RuntimeError("Expected control not verified; no dispatch")
def verified_click(a,source,target,destination,*,timeout=3,goal_timeout=5):
    """One reviewed click with independent destination evidence.
    A visible target alone is never completion; no replay after dispatch.
    """
    if isinstance(goal_timeout,bool) or not isinstance(goal_timeout,(int,float)) or not __import__("math").isfinite(goal_timeout) or goal_timeout<=0:raise ValueError("Goal wait budget")
    f,n=await_control(a,source,target,timeout)
    if destination(f):raise RuntimeError("Destination already present; ambiguous transition")
    a.act("click",n["id"])
    try:g=r.settled_window(a,True,lambda z:z.get("package")==a.pkg and destination(z),timeout=goal_timeout)
    except RuntimeError as err:raise RuntimeError("Action dispatched; destination unverified; no replay") from err
    if not r.geometry_valid(g) or not destination(g):raise RuntimeError("Destination unverified; no replay")
    return g
def clear_expression(a,expected,source,destination,*,timeout=3,goal_timeout=5):
    """Clear only the reviewed transient calculator expression, not data/history.
    Native verification is mandatory; never fall back to coordinate taps.
    """
    if a.pkg!="com.miui.calculator" or not isinstance(expected,str) or not expected or len(expected)>120:
        raise ValueError("Local expression scope")
    if a.call("core").get("reviewed_local_expression_clear") is not True:raise RuntimeError("Reviewed action capability unavailable")
    def matches(f):
        editors=[n for n in f["nodes"] if n.get("editable")]
        return source(f) and len(editors)==1 and editors[0].get("view_id")==a.pkg+":id/expression" and editors[0].get("text")==expected
    def target(n):
        return n.get("view_id")==a.pkg+":id/btn_c_s" and n.get("class")=="android.widget.ImageView" and n.get("description")=="xóa"
    f,n=await_control(a,matches,target,timeout)
    if destination(f):raise RuntimeError("Clear destination already present")
    a.act("clear_local_expression",n["id"],effect="edit",expected_expression=expected)
    try:return r.settled_window(a,True,lambda z:z.get("package")==a.pkg and destination(z),timeout=goal_timeout)
    except RuntimeError as err:raise RuntimeError("Expression clear dispatched; outcome unverified; no replay") from err
def norm(s):return str(s).strip().casefold()
def contains(f,label):
    return any(norm(n.get(k,""))==norm(label) for n in f["nodes"] for k in ("text","description"))
def gallery_goal(f):
    return rr.has(f,["Album","Tất cả ảnh","Camera"])
def trash_goal(f):
    # Require toolbar title, not a drawer entry; drawer and home controls must be absent.
    return any(norm(n.get("text",""))=="recycle bin" and n["bounds"][1]<400 for n in f["nodes"]) and not rr.has(f,["Home","Main storage"])
def click(a,f,labels):
    try:a.act("click",r.exact(f,labels))
    except RuntimeError as e:
        if str(e) not in {"Node changed; observe again","Window geometry changed; observe again"}:raise
        g=stable(a)
        a.act("click",r.exact(g,labels))
def await_goal(a,goal):
    for _ in range(8):
        time.sleep(.25);f=a.observe(True)
        if goal(f):return True
    return False
def gallery(c):
    a=r.open_app("com.miui.gallery",c);f=stable(a)
    if gallery_goal(f):return {"status":"ALREADY_DONE","actions":0}
    click(a,f,["Bộ sưu tập"])
    return {"status":"PASS" if await_goal(a,gallery_goal) else "UNVERIFIED","actions":1}
def files(c):
    a=r.open_app("com.alphainventor.filemanager",c);f=stable(a)
    if trash_goal(f):return {"status":"ALREADY_DONE","actions":0}
    count=0
    if not rr.has(f,["Recycle Bin","Home"]):
        click(a,f,["Open navigation drawer"]);count+=1;f=stable(a)
    if not rr.has(f,["Recycle Bin","Home"]):return {"status":"UNVERIFIED","actions":count}
    hits=[n for n in f["nodes"] if norm(n.get("text",""))=="recycle bin"]
    if len(hits)!=1:return {"status":"AMBIGUOUS","actions":count}
    n=hits[0]
    # Tap the exact, uniquely labeled navigation row on current stable frame.
    b=n["bounds"];x=(b[0]+b[2])/2;y=(b[1]+b[3])/2
    a.act("tap_xy",effect="navigate",x=x,y=y);count+=1
    return {"status":"PASS" if await_goal(a,trash_goal) else "UNVERIFIED","actions":count,"deleted":False}
def browser(c):
    a=r.open_app("com.android.chrome",c);f=stable(a)
    if any(n.get("editable") for n in f["nodes"]):return {"status":"PASS","scope":"editable address/search control visible","actions":0}
    click(a,f,["Search"]); 
    return {"status":"PASS" if await_goal(a,lambda f:any(n.get("editable") for n in f["nodes"])) else "UNVERIFIED","scope":"search field focus only","actions":1}
def selftest():
    f={"nodes":[{"text":"Recycle Bin","bounds":[0,700,100,750]},{"text":"Home"},{"text":"Main storage"}]}
    assert not trash_goal(f)
    assert trash_goal({"nodes":[{"text":"Recycle Bin","bounds":[0,200,200,300]}]})
    assert gallery_goal({"nodes":[{"text":s} for s in ("Album","Tất cả ảnh","Camera")]})
    print(json.dumps({"mock_checks":3,"status":"PASS"}))
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest();sys.exit()
    if sys.argv[1:]!=["--suite"]:sys.exit("Use --selftest or --suite")
    rows=[]
    with open(u.BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with r.Session() as s:
            for name,fn in [("gallery_collections",gallery),("recycle_bin",files),("browser_search_focus",browser)]:
                t=time.monotonic()
                try:d=fn(s.call)
                except Exception as e:d={"status":"UNVERIFIED","reason":str(e)[:160]}
                row={"test":name,**d,"ms":round((time.monotonic()-t)*1000)}
                rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    r.receipt(rows)
