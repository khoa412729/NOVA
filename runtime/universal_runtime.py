#!/usr/bin/env python3
"""Finite request-scoped session, read-only navigation, verification and receipts."""
import ui_agent as u,graph_runner as gr,recipe_runner as rr
import local_vision as lv,vision_agent as v
import json,sys,time,subprocess,select,fcntl,uuid,statistics,os,re
BASE=u.BASE
class CommandError(RuntimeError):
    """Preserve native receipts, including partial and cancelled jobs."""
    def __init__(self, response):
        super().__init__(response.get("error", "Rejected"))
        self.status = response.get("status")
        self.data = response.get("data")

class Session:
    def _start(self):
        self._last_window_shot_started=None
        self.p=subprocess.Popen(["node",str(BASE/"ui_session.cjs")],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,bufsize=1)
    def _close(self):
        p=self.p
        if p.stdin:
            try:p.stdin.close()
            except BrokenPipeError:pass
        try:p.wait(timeout=2)
        except subprocess.TimeoutExpired:
            p.terminate()
            try:p.wait(timeout=2)
            except subprocess.TimeoutExpired:p.kill();p.wait(timeout=2)
        if p.stdout:p.stdout.close()
    def __enter__(self):
        self._establish()
        return self
    def _establish(self):
        # Establish a read-only handshake before exposing any operation to callers.
        # Only a classified pre-dispatch network failure allows one fresh connection.
        for attempt in range(2):
            self._start()
            try:
                self.handshake=self._exchange("ping")["data"]
                if self.handshake.get("pong") is not True:raise RuntimeError("Session ping not verified")
                return
            except Exception as err:
                self._close()
                if attempt or str(err)!="Session handshake transient; no dispatch":raise
                time.sleep(.35)
        raise RuntimeError("Session unavailable")
    def __exit__(self,*args):
        self._close()
        self.p=None
    def call(self,action,params=None):
        return self.response(action,params)["data"]
    def response(self,action,params=None):
        if self.p is None:raise RuntimeError("Session ended")
        if self.p.poll() is not None:
            self._close()
            self._establish()
        return self._exchange(action,params)
    def _exchange(self,action,params=None):
        if action in {"window-shot","screenshot"}:
            # Android AccessibilityService requires >333 ms between requests
            # to the same window. Use a short transport margin, not a retry loop.
            last=self._last_window_shot_started
            if last is not None:
                delay=.40-(time.monotonic()-last)
                if delay>0:time.sleep(delay)
            self._last_window_shot_started=time.monotonic()
        timeout=u.request_timeout(action,params)+3
        try:
            self.p.stdin.write(json.dumps({"action":action,"params":params},ensure_ascii=False)+"\n")
            self.p.stdin.flush()
        except OSError as err:
            self._close()
            raise RuntimeError("Connection closed; outcome uncertain") from err
        if not select.select([self.p.stdout],[],[],timeout)[0]:
            self.p.terminate();self._close();raise RuntimeError("Transport timeout; outcome uncertain")
        raw=self.p.stdout.readline()
        if not raw:
            self._close();raise RuntimeError("Connection closed; outcome uncertain")
        d=json.loads(raw)
        if not d.get("ok"):raise CommandError(d)
        return d
def geometry_valid(f):
    g=f.get("geometry",{});b=g.get("window_bounds",[]);size=g.get("display_size",[])
    return bool(g.get("window_bounds_verified") and g.get("display_id")==0 and len(b)==4 and len(size)==2 and 0<=b[0]<b[2]<=size[0] and 0<=b[1]<b[3]<=size[1] and f.get("nodes") and not f.get("truncated") and not f.get("sensitive_fields_omitted"))
def settled_window(a,include_text=False,predicate=lambda f:True,timeout=7):
    deadline=time.monotonic()+timeout;previous=None;stable_since=None
    while time.monotonic()<deadline:
        try:f=a.observe(include_text)
        except RuntimeError as e:
            if str(e) not in {"App changed or window restricted","Wrong window","UI request failed","Window geometry changed; observe again","Screen changed; observe again","Requested window unavailable"}:raise
            previous=None;stable_since=None;time.sleep(.2);continue
        if f.get("sensitive_fields_omitted"):raise RuntimeError("Sensitive window")
        key=(f["window"],f.get("geometry"))
        if geometry_valid(f) and predicate(f):
            if key!=previous:stable_since=time.monotonic()
            elif stable_since is not None and time.monotonic()-stable_since>=.45:return f
            previous=key
        else:previous=None;stable_since=None
        time.sleep(.18)
    raise RuntimeError("Stable app window not verified; no action")
# Only a previously verified read-only child activity may be unwound.
# Unknown packages, arbitrary pages, editors, and sensitive windows remain blocked.
RESTORED_CHILDREN={
    ("com.android.settings","com.miui.securitycenter"):(
        "com.miui.securitycenter:id/action_bar_title_expand","Dung lượng lưu trữ",
        "com.android.settings:id/title","Bộ nhớ"),
}
def reviewed_child(f,parent,child):
    rule=RESTORED_CHILDREN.get((parent,child))
    if not rule or f.get("package")!=child or not geometry_valid(f):return False
    vid,label,_,_=rule
    if any(n.get("editable") for n in f["nodes"]):return False
    return sum(n.get("view_id")==vid and n.get("text")==label for n in f["nodes"])==1
def restore_parent(pkg,c,child):
    if (pkg,child) not in RESTORED_CHILDREN:raise RuntimeError("Unreviewed restored activity; no action")
    if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input recovery")
    a=u.Agent(child,c)
    f=settled_window(a,True,lambda f:reviewed_child(f,pkg,child),timeout=2)
    if c("ui-current").get("package")!=child:raise RuntimeError("Restored activity changed; no action")
    _,_,vid,label=RESTORED_CHILDREN[(pkg,child)]
    a.act("back")
    parent=u.Agent(pkg,c)
    settled_window(parent,True,lambda f:f.get("package")==pkg and sum(n.get("view_id")==vid and n.get("text")==label for n in f["nodes"])==1)
    return parent
def open_app(pkg,c,*,include_text=False):
    a=u.Agent(pkg,c)
    try:current=c("ui-current",{"package":pkg}).get("package")
    except RuntimeError as e:
        if str(e) not in ("No accessible app window","Requested window unavailable or device locked"):raise
        current=None
    if current!=pkg:
        c("ui-open",{"package":pkg})
        # Launch may restore a child activity in the same Android task.
        # Read-only detection first; at most one verified Back, never relaunch.
        if any(parent==pkg for parent,_ in RESTORED_CHILDREN):
            deadline=time.monotonic()+2.5
            while time.monotonic()<deadline:
                try:current=c("ui-current").get("package")
                except RuntimeError as e:
                    if str(e) not in ("No accessible app window","Requested window unavailable or device locked"):raise
                    current=None
                if current==pkg:break
                if (pkg,current) in RESTORED_CHILDREN:
                    return restore_parent(pkg,c,current)
                time.sleep(.18)
    settled_window(a,include_text)
    return a
def exact(f,labels):
    labels={x.casefold() for x in labels}
    matches=[n for n in f.get("nodes",[]) if n.get("clickable") and n.get("enabled",True) and any(str(n.get(k,"")).strip().casefold() in labels for k in ("text","description"))]
    if len(matches)!=1:raise RuntimeError("Navigation target absent or ambiguous")
    return matches[0]["id"]
def navigate(a,labels,goal):
    f=a.observe(True)
    if rr.has(f,goal):return {"status":"ALREADY_DONE","actions":0}
    for attempt in range(2):
        try:a.act("click",exact(f,labels));break
        except RuntimeError as e:
            if attempt or str(e)!="Node changed; observe again":raise
            f=a.observe(True)
            if rr.has(f,goal):return {"status":"ALREADY_DONE","actions":0}
    for i in range(8):
        time.sleep(.25);f=a.observe(True)
        if rr.has(f,goal):return {"status":"PASS","actions":1}
    return {"status":"UNVERIFIED","actions":1,"retry":False}
def receipt(records):
    # No screen contents, file names, screenshots or message text in receipts.
    p=BASE/"universal-receipts.jsonl"
    run=uuid.uuid4().hex
    with p.open("a") as fp:
        fp.write(json.dumps({"run":run,"timestamp":int(time.time()),"results":records},ensure_ascii=False)+"\n")
        fp.flush();os.fsync(fp.fileno())
    return run
def suite(c):
    results=[]
    def run(name,fn):
        t=time.monotonic()
        try:
            d=fn()
            if d is False:raise RuntimeError("Verification failed")
            if isinstance(d,dict) and d.get("status") in {"UNVERIFIED","UNKNOWN_STATE","LIMIT","UNEXPECTED_TRANSITION"}:raise RuntimeError(d["status"])
            out={"test":name,"status":"PASS","ms":round((time.monotonic()-t)*1000)}
            if isinstance(d,dict):out["details"]=d
        except Exception as e:out={"test":name,"status":"FAIL","reason":str(e)[:160],"ms":round((time.monotonic()-t)*1000)}
        results.append(out);print(json.dumps(out,ensure_ascii=False),flush=True)
        return out["status"]=="PASS"
    run("core",lambda:u.compatible(c("core")))
    def ping():
        times=[]
        for _ in range(20):
            t=time.monotonic()
            if c("ping").get("pong") is not True:raise RuntimeError("Bad ping")
            times.append((time.monotonic()-t)*1000)
        return {"count":len(times),"median_ms":round(statistics.median(times),2),"max_ms":round(max(times),2)}
    run("persistent_transport",ping)
    run("discover_apps",lambda:{"count":len(c("apps")["apps"])})
    g=json.loads((BASE/"recipes/settings-graph.json").read_text())
    def settings():
        a=open_app(g["package"],c)
        out=gr.run(g,a,"about")
        if out["status"] not in {"PASS","ALREADY_DONE"}:raise RuntimeError(out["status"])
        return out
    if run("settings_route",settings):
        run("settings_no_redundant_actions",lambda:gr.run(g,u.Agent(g["package"],c),"about")["actions"]==0)
    def inspect(pkg):
        a=open_app(pkg,c);f=a.observe(False)
        if not f.get("nodes"):raise RuntimeError("Empty UI")
        return {"nodes":len(f["nodes"]),"package":pkg}
    for name,pkg in [("gallery","com.miui.gallery"),("files_google","com.google.android.apps.nbu.files"),("filemanager_plus","com.alphainventor.filemanager"),("filemanager_xiaomi","com.mi.android.globalFileexplorer")]:
        run(name,lambda pkg=pkg:inspect(pkg))
    def browse():
        a=open_app("com.mi.android.globalFileexplorer",c)
        f=a.observe(True)
        if rr.has(f,["Duyệt"]) and any(n.get("text") in {"Bộ nhớ trong","Bộ nhớ","Tải xuống","Download","Bộ nhớ trong dùng chung","Bộ nhớ thiết bị"} for n in f["nodes"]):return {"actions":0,"verified":True}
        if not any(n.get("text")=="Gần đây" for n in f["nodes"]):raise RuntimeError("Recent page not verified")
        for attempt in range(2):
            try:a.act("click",exact(f,["Duyệt"]));break
            except RuntimeError as e:
                if attempt or str(e)!="Node changed; observe again":raise
                f=a.observe(True)
                if not rr.has(f,["Gần đây"]):raise RuntimeError("Source changed")
        for _ in range(8):
            time.sleep(.25);f=a.observe(True)
            if any(n.get("text")=="Duyệt" for n in f["nodes"]) and any(n.get("text") in {"Bộ nhớ trong","Bộ nhớ","Tải xuống","Download","Bộ nhớ trong dùng chung","Bộ nhớ thiết bị"} for n in f["nodes"]):
                return {"actions":1,"verified":True}
        raise RuntimeError("Browse destination not verified")
    run("xiaomi_files_browse",browse)
    def menu():
        a=open_app("com.alphainventor.filemanager",c);f=a.observe(True)
        if any(n.get("description")=="Close navigation drawer" for n in f["nodes"]):
            trash=any(any(str(n.get(k,"")).strip().casefold() in {"trash","recycle bin","thùng rác","bin"} for k in ("text","description")) for n in f["nodes"])
            return {"drawer_verified":True,"trash_visible":trash,"actions":0}
        if not any(n.get("description")=="Open navigation drawer" for n in f["nodes"]):raise RuntimeError("Drawer button absent")
        for attempt in range(2):
            try:a.act("click",exact(f,["Open navigation drawer"]));break
            except RuntimeError as e:
                if attempt or str(e)!="Node changed; observe again":raise
                f=a.observe(True)
        for _ in range(6):
            time.sleep(.25);f=a.observe(True)
            trash=[n for n in f["nodes"] if any(str(n.get(k,"")).strip().casefold() in {"trash","recycle bin","thùng rác","bin"} for k in ("text","description"))]
            if trash:return {"drawer_verified":True,"trash_visible":True}
            if any(n.get("description")=="Close navigation drawer" for n in f["nodes"]):return {"drawer_verified":True,"trash_visible":False}
        raise RuntimeError("Drawer destination not verified")
    run("filemanager_drawer",menu)
    def shot():
        a=open_app("com.android.settings",c)
        f,d,raw=v.capture(a.pkg,c)
        img=lv.decode(raw)
        return {"width":d["width"],"height":d["height"],"decoded":list(img[:2]),"bytes":len(raw)}
    run("nonfixture_vision",shot)
    receipt(results)
    print(json.dumps({"total":len(results),"pass":sum(x["status"]=="PASS" for x in results),"no_delete_or_send":True}),flush=True)
def selftest():
    f={"nodes":[{"id":"1","clickable":True,"description":"Open"}]}
    assert exact(f,["open"])=="1"
    for nodes in [[],f["nodes"]*2]:
        try:exact({"nodes":nodes},["Open"]);assert False
        except RuntimeError:pass
    p="com.android.settings";q="com.miui.securitycenter";vid,label,_,_=RESTORED_CHILDREN[(p,q)]
    f={"package":q,"geometry":{"window_bounds_verified":True,"display_id":0,"window_bounds":[0,0,100,200],"display_size":[100,200]},"nodes":[{"view_id":vid,"text":label}]}
    assert reviewed_child(f,p,q)
    for bad in ({**f,"truncated":True},{**f,"sensitive_fields_omitted":True},{**f,"package":"other.app"},{**f,"nodes":f["nodes"]*2},{**f,"nodes":f["nodes"]+[{"editable":True}]},{**f,"nodes":[{"view_id":vid,"text":"Other page"}]}):assert not reviewed_child(bad,p,q)
    assert not reviewed_child(f,"other.app",q)
    def no_call(*a,**k):raise AssertionError("Unexpected dispatch")
    try:restore_parent(p,no_call,"other.app");assert False
    except RuntimeError:pass
    print(json.dumps({"status":"PASS","checks":12,"mock":True}))
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest();sys.exit(0)
    if sys.argv[1:]!=["--suite"]:sys.exit("Use --suite or --selftest")
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with Session() as s:suite(s.call)
