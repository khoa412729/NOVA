"""Single finite, guarded entry point for verified POCO workflows. No ACC dependency."""
import json,sys,time,fcntl,uuid,os
import universal_runtime as rt,ui_agent as u,adaptive_runtime as ad,visual_focus as vf
import input_runtime as ir,graph_runner as gr,workflow as w
BASE=u.BASE
SEARCH={
 "google_files":("com.google.android.apps.nbu.files","com.google.android.apps.nbu.files:id/search_box"),
 "xiaomi_files":("com.mi.android.globalFileexplorer","android:id/input"),
 "filemanager_plus":("com.alphainventor.filemanager","com.alphainventor.filemanager:id/edit"),
 "chrome":("com.android.chrome","com.android.chrome:id/url_bar"),
}
def selector(name,n):
    p,_=SEARCH[name]
    if name=="google_files":return n.get("editable") and n.get("showing_hint") and n.get("view_id")==p+":id/search_bar"
    if name=="xiaomi_files":return n.get("clickable") and n.get("description")=="Tìm kiếm"
    if name=="filemanager_plus":return n.get("clickable") and n.get("view_id")==p+":id/menu_search"
    if name=="chrome":return n.get("editable") and n.get("showing_hint") and n.get("view_id")==p+":id/search_box_text"
    return False
def navigate_control(a,match,*,frame=None):
    """Use a unique semantic control first; vision only for non-clickable labels or rejected actions."""
    f=ad.stable(a) if frame is None else frame
    if f.get("sensitive_fields_omitted"):raise RuntimeError("Sensitive window")
    if not rt.geometry_valid(f):raise RuntimeError("Navigation window unverified")
    n=vf.unique(f,match)
    node=n.get("id") if n.get("clickable") else None
    if not node:
        import recipe_runner as rr
        if n.get("text"):
            try:node=rr.target_node(f,n["text"])
            except RuntimeError:pass
    if not node:return vf.guarded_tap(a,match)
    for attempt in range(2):
        try:
            a.act("click",node)
            return {"method":"accessibility"}
        except RuntimeError as err:
            if str(err)=="Action rejected; observe again":
                return vf.guarded_tap(a,match)
            if attempt or str(err) not in {"Node changed; observe again","Window geometry changed; observe again","Observation expired; observe again"}:raise
            new=ad.stable(a)
            if new["window"]!=f["window"]:raise RuntimeError("Navigation window changed")
            target=vf.unique(new,match)
            if target.get("view_id")!=n.get("view_id") or target.get("text")!=n.get("text") or target.get("description")!=n.get("description"):raise RuntimeError("Target identity changed")
            f=new;n=target
            if n.get("clickable"):node=n["id"]
            else:
                import recipe_runner as rr
                node=rr.target_node(f,n["text"])
    raise RuntimeError("Navigation not verified")
def xiaomi_ad_overlay(f):
    pkg=SEARCH["xiaomi_files"][0]
    if f.get("package")!=pkg or not rt.geometry_valid(f):return False
    nodes=f["nodes"]
    return (any(n.get("view_id")==pkg+":id/columbus_privacy_ad_os" and n.get("text")=="QC" for n in nodes)
        and any(n.get("view_id")=="__mimg" and n.get("class")=="android.widget.ImageButton" for n in nodes)
        and not any(n.get("editable") or selector("xiaomi_files",n) for n in nodes))
def dismiss_reviewed_overlay(a,f,overlay,destination,settle=rt.settled_window):
    # Generic bounded recovery for explicitly reviewed, non-editing overlays.
    # No click on advertisement, privacy control or guessed coordinates.
    if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input recovery")
    def valid(z):
        return z.get("package")==a.pkg and rt.geometry_valid(z) and not any(n.get("editable") for n in z["nodes"]) and overlay(z)
    if not valid(f):raise RuntimeError("Overlay not verified; no action")
    old=(f["window"],f["geometry"])
    fresh=settle(a,True,lambda z:valid(z) and (z["window"],z["geometry"])==old)
    if not valid(fresh) or (fresh["window"],fresh["geometry"])!=old:raise RuntimeError("Overlay changed; no action")
    a.act("back")
    # No second Back or automatic relaunch if outcome is not verified.
    result=settle(a,True,lambda z:z.get("package")==a.pkg and rt.geometry_valid(z) and not overlay(z) and destination(z))
    if result.get("package")!=a.pkg or not rt.geometry_valid(result) or overlay(result) or not destination(result):raise RuntimeError("Overlay destination not verified")
    return result,1
def search_page_kind(f,name):
    pkg,resource=SEARCH[name]
    if f.get("package")!=pkg or not rt.geometry_valid(f):return None
    if name=="xiaomi_files" and xiaomi_ad_overlay(f):return "overlay"
    editors=[n for n in f["nodes"] if n.get("editable")]
    focused=[n for n in editors if n.get("focused")]
    if len(focused)==1 and focused[0].get("view_id")==resource:
        n=focused[0]
        if len(editors)!=1 or not n.get("enabled",True) or ir.value(n)!="":raise RuntimeError("Unexpected or nonempty editor")
        return "editor"
    if name=="xiaomi_files" and editors:
        # A previously focused search page may be restored without input focus.
        # Wait for it; never overwrite a draft or guess another control.
        if len(editors)!=1 or editors[0].get("view_id")!=resource or ir.value(editors[0])!="":raise RuntimeError("Unexpected or nonempty editor")
        return None
    if sum(bool(n.get("enabled",True) and selector(name,n)) for n in f["nodes"])==1:return "entry"
    return None
def settled_search_page(a,name):
    # A stable window is not necessarily a ready search page.
    # Require the same reviewed semantic state over successive observations.
    previous=None
    def ready(f):
        nonlocal previous
        kind=search_page_kind(f,name)
        if kind is None:
            previous=None
            return False
        key=(f["window"],kind,tuple((n.get("view_id"),n.get("class"),n.get("bounds")) for n in f["nodes"] if n.get("editable") or selector(name,n)))
        same=key==previous;previous=key
        return same
    return rt.settled_window(a,True,ready,timeout=8)
def await_search_page(a,f,name):
    if name!="xiaomi_files" or not xiaomi_ad_overlay(f):return f,0
    return dismiss_reviewed_overlay(a,f,xiaomi_ad_overlay,lambda z:search_page_kind(z,name) in {"editor","entry"})
def search_editor(c,name):
    pkg,resource=SEARCH[name]
    a=rt.open_app(pkg,c)
    f=settled_search_page(a,name) if name=="xiaomi_files" else ad.stable(a)
    f,overlay_actions=await_search_page(a,f,name)
    hits=[n for n in f["nodes"] if n.get("editable") and n.get("focused")]
    if hits:
        if len(hits)!=1 or ir.value(hits[0])!="":raise RuntimeError("Unexpected or nonempty editor")
        if hits[0].get("view_id")==resource:return vf.get_editor(a),overlay_actions
        # Google Files exposes the focused landing search bar before opening its actual search editor.
        if name!="google_files" or not selector(name,hits[0]):raise RuntimeError("Unexpected editor resource")

    if name=="filemanager_plus" and not vf.candidates(f,lambda n:selector(name,n)):
        navigate_control(a,lambda n:n.get("text")=="Downloads" and n.get("view_id","").endswith(":id/name"))
        f=ad.stable(a)
        if not any(n.get("view_id","").endswith(":id/title") and n.get("text")=="Downloads" for n in f["nodes"]):raise RuntimeError("Downloads not verified")
        actions=1
    else:actions=0
    # For Xiaomi use the already verified frame, not a second independent
    # stability probe that might observe a different overlay/transition.
    navigate_control(a,lambda n:selector(name,n),frame=f if name=="xiaomi_files" else None)
    e=vf.get_editor(a)
    if e.view_id!=resource:raise RuntimeError("Unexpected editor resource")
    return e,actions+1+overlay_actions
def verified_replace(e,t,expected):
    try:return e.replace(t,expected=expected)
    except RuntimeError as err:
        if str(err) not in {"Node changed; observe again","Window geometry changed; observe again","Observation expired; observe again"}:raise
        # These exact errors are pre-action rejections. One refresh, never an uncertain retry.
        if ir.value(e.observe())!=expected:raise RuntimeError("Expected text changed")
        return e.replace(t,expected=expected)
def test_input(c,name):
    e,actions=search_editor(c,name)
    marker="POCO-QA-"+uuid.uuid4().hex[:8]
    p=BASE/"visual-focus-pending.json"
    with p.open("x") as fp:
        json.dump({"package":e.a.pkg,"view_id":e.view_id,"marker":marker},fp);fp.flush();os.fsync(fp.fileno())
    verified_replace(e,marker,"")
    verified_replace(e,"",marker)
    p.unlink()
    return {"status":"PASS","navigation_actions":actions,"input_verified":True,"cleanup_verified":True,"submitted":False}
def settings(c,goal):
    g=json.loads((BASE/"recipes/settings-graph.json").read_text())
    return gr.run(g,rt.open_app(g["package"],c),goal)
class SelfEditor(ir.Editor):
    def observe(self):
        f=self.a.observe(True)
        if f.get("sensitive_fields_omitted") or f.get("truncated"):raise RuntimeError("Incomplete or sensitive Messenger window")
        if self.window is not None and self.window!=f["window"]:raise RuntimeError("Conversation changed")
        self.window=f["window"]
        if sum(n.get("description")==w.self_name()+", Chi tiết chuỗi bài" for n in f["nodes"])!=1:raise RuntimeError("Self header not verified")
        hits=[n for n in f["nodes"] if n.get("editable") and n.get("enabled") and n.get("class")=="android.widget.EditText"]
        if len(hits)!=1:raise RuntimeError("Composer absent or ambiguous")
        return hits[0]
def messenger(c):
    # Explicitly re-enter the verified self row; no reliance on header alone.
    w.messenger_ready()
    d=w.call("prepare-self")
    if not (d.get("row_clicked") and d.get("candidate_header") and d.get("empty_composer")):raise RuntimeError("Empty self chat not verified")
    a=u.Agent("com.facebook.orca",c);e=SelfEditor(a,"Nhắn tin")
    n=e.observe()
    if ir.value(n)!="":raise RuntimeError("Existing draft; no overwrite")
    marker="POCO_TEST_"+uuid.uuid4().hex[:8]+" tiếng Việt"
    p=BASE/"visual-focus-pending.json"
    with p.open("x") as fp:
        json.dump({"package":a.pkg,"view_id":n.get("view_id"),"window":e.window,"marker":marker,"self_chat":True},fp);fp.flush();os.fsync(fp.fileno())
    # ACTION_SET_TEXT does not require keyboard focus on this editable node.
    verified_replace(e,marker,"")
    verified_replace(e,"",marker)
    p.unlink()
    return {"status":"PASS","draft_verified":True,"cleanup_verified":True,"sent":False,"method":"verified_editable_without_focus"}
def gui_search_fixture(c):
    # Search a uniquely named text fixture in the filesystem-backed File Manager+.
    from pathlib import Path
    marker="POCO-QA-"+uuid.uuid4().hex[:12]+".txt"
    p=Path("/sdcard/Download")/marker
    with p.open("x") as fp:fp.write("POCO execution test\n")
    try:
        e,actions=search_editor(c,"filemanager_plus")
        pending=BASE/"visual-focus-pending.json"
        with pending.open("x") as fp:
            json.dump({"package":e.a.pkg,"view_id":e.view_id,"marker":marker},fp);fp.flush();os.fsync(fp.fileno())
        verified_replace(e,marker,"")
        found=False
        try:
            for _ in range(12):
                f=e.a.observe(True)
                hits=[n for n in f["nodes"] if not n.get("editable") and n.get("text")==marker and n.get("view_id","").endswith(":id/name")]
                if len(hits)==1:found=True;break
                time.sleep(.3)
            if not found:
                # Only observe the dialog's public search control labels and roles.
                print(json.dumps({"diagnostic":"file_search","controls":[{k:n.get(k) for k in ("id","view_id","class","description","text")} for n in f["nodes"] if n.get("clickable") and (n.get("text","").casefold() in {"search","tìm kiếm","ok","cancel","hủy"} or n.get("description","").casefold() in {"search","tìm kiếm"})]}),flush=True)
        finally:
            verified_replace(e,"",marker);pending.unlink()
        return {"status":"PASS" if found else "UNVERIFIED","search_result_verified":found,"input_cleanup_verified":True,"navigation_actions":actions,"synthetic_file_only":True,"app":"filemanager_plus"}
    finally:p.unlink(missing_ok=True)
def find_local_file(directory,name,limit=None):
    """Exact name, one permitted directory, no symlink traversal or broad scan."""
    from pathlib import Path
    root=Path(directory).resolve()
    allowed=Path("/sdcard/Download").resolve()
    if root!=allowed or not name or Path(name).name!=name or name in {".",".."}:raise ValueError("Search outside approved directory")
    # Exact lookup avoids scanning unrelated files or a fixed entry count.
    import stat
    p=root/name
    try:st=p.lstat()
    except FileNotFoundError:raise RuntimeError("File absent or ambiguous") from None
    if not stat.S_ISREG(st.st_mode):raise RuntimeError("File absent or ambiguous")
    return p
def hash_local_file(p,limit=None):
    # Stream one regular file; reject symlink substitution and changed metadata.
    import hashlib,stat
    from pathlib import Path
    p=Path(p)
    fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as f:
        before=os.fstat(f.fileno())
        if not stat.S_ISREG(before.st_mode):raise RuntimeError("Unsupported file type")
        if limit is not None and before.st_size>limit:raise RuntimeError("Owner file verification budget exceeded")
        h=hashlib.sha256();n=0
        for chunk in iter(lambda:f.read(1024*1024),b""):
            n+=len(chunk)
            if limit is not None and n>limit:raise RuntimeError("Owner file verification budget exceeded")
            h.update(chunk)
        after=os.fstat(f.fileno());path_stat=p.lstat()
        key=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
        if n!=before.st_size or key(before)!=key(after) or key(after)!=key(path_stat):raise RuntimeError("File changed during verification")
        return h.hexdigest()
def reconcile_inventory(expected,actual):
    """Exact filename/byte-length multiset comparison; report missing and extra entries."""
    from collections import Counter
    def keys(rows):return Counter((x["name"],int(x["size"])) for x in rows)
    want,got=keys(expected),keys(actual)
    return {"match":want==got,"missing":list((want-got).elements()),"extra":list((got-want).elements())}

def stage_verified_files(source,destination,files):
    """Copy explicitly listed immutable artifacts, then verify the staged bytes."""
    import shutil
    from pathlib import Path
    source,destination=Path(source),Path(destination)
    destination.mkdir(parents=True,exist_ok=True)
    for f in files:
        name=f["name"]
        if Path(name).name!=name:raise ValueError("Invalid file name")
        src=source/name;target=destination/name
        if hash_local_file(src)!=f["sha256"]:raise RuntimeError("Source hash mismatch: "+name)
        if not target.exists():shutil.copyfile(src,target)
        if hash_local_file(target)!=f["sha256"]:raise RuntimeError("Staging copy mismatch: "+name)
    actual=[{"name":p.name,"size":p.stat().st_size} for p in destination.iterdir() if p.is_file()]
    result=reconcile_inventory(files,actual)
    if not result["match"]:raise RuntimeError("Staging inventory mismatch")
    return result

def fixture_file(c):
    import hashlib
    from pathlib import Path
    root=Path("/sdcard/Download")
    marker="POCO-QA-"+uuid.uuid4().hex[:16]+".txt"
    p=root/marker
    payload=("POCO verification "+uuid.uuid4().hex+"\n").encode()
    with p.open("xb") as fp:fp.write(payload)
    try:
        found=find_local_file(root,marker)
        expected=hashlib.sha256(payload).hexdigest()
        if found.resolve()!=p.resolve() or hashlib.sha256(found.read_bytes()).hexdigest()!=expected:raise RuntimeError("File verification failed")
    finally:p.unlink(missing_ok=True)
    if p.exists():raise RuntimeError("Fixture cleanup failed")
    return {"status":"PASS","method":"termux_exact_filename","file_content_verified":True,"cleanup_verified":True,"gui_search_verified":False}
GOALS={
 "settings.about":lambda c:settings(c,"about"),
 "gallery.collections":ad.gallery,
 "messenger.draft_qa":messenger,
 "files.find_fixture":fixture_file,
 **{"input."+k:lambda c,k=k:test_input(c,k) for k in SEARCH},
}
def invoke(c,goal):
    if goal not in GOALS:raise ValueError("Unknown or unsupported goal")
    if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending editor recovery; stopped")
    start=time.monotonic()
    try:
        d=GOALS[goal](c)
        status=d.get("status")
        if status not in {"PASS","ALREADY_DONE"}:status="UNVERIFIED"
        row={"goal":goal,"status":status,"details":d}
    except Exception as e:row={"goal":goal,"status":"UNVERIFIED","reason":str(e)[:160]}
    row["ms"]=round((time.monotonic()-start)*1000)
    rt.receipt([row]);return row
def selftest():
    assert selector("google_files",{"editable":True,"showing_hint":True,"view_id":SEARCH["google_files"][0]+":id/search_bar"})
    assert not selector("chrome",{"editable":True,"view_id":SEARCH["chrome"][1]})
    assert not selector("filemanager_plus",{"clickable":True,"view_id":"wrong"})
    assert "send" not in GOALS and "delete" not in GOALS
    assert len(GOALS)==8
    pkg=SEARCH["xiaomi_files"][0]
    frame={"package":pkg,"geometry":{"window_bounds_verified":True,"display_id":0,"window_bounds":[0,0,100,200],"display_size":[100,200]},"nodes":[{"view_id":pkg+":id/columbus_privacy_ad_os","text":"QC"},{"view_id":"__mimg","class":"android.widget.ImageButton"}]}
    assert xiaomi_ad_overlay(frame)
    for bad in ({**frame,"truncated":True},{**frame,"sensitive_fields_omitted":True},{**frame,"package":"other.app"},{**frame,"nodes":frame["nodes"]+[{"editable":True}]},{**frame,"nodes":frame["nodes"][:1]}):assert not xiaomi_ad_overlay(bad)
    frame["window"]=7
    dest={**frame,"window":8,"nodes":[{"view_id":"android:id/input","editable":True,"focused":True,"showing_hint":True}]}
    class FakeOverlay:
        def __init__(self):self.pkg=pkg;self.actions=[]
        def act(self,action):self.actions.append(action)
    def settle(a,include_text,predicate):
        z=dest if a.actions else frame
        if not predicate(z):raise RuntimeError("State not verified")
        return z
    ready=lambda z:len(z["nodes"])==1 and z["nodes"][0].get("view_id")=="android:id/input"
    a=FakeOverlay();assert dismiss_reviewed_overlay(a,frame,xiaomi_ad_overlay,ready,settle)==(dest,1) and a.actions==["back"]
    a=FakeOverlay()
    try:dismiss_reviewed_overlay(a,{**frame,"truncated":True},xiaomi_ad_overlay,ready,settle);assert False
    except RuntimeError:assert not a.actions
    a=FakeOverlay()
    try:dismiss_reviewed_overlay(a,frame,xiaomi_ad_overlay,lambda z:False,settle);assert False
    except RuntimeError:assert a.actions==["back"]
    a=FakeOverlay()
    def changed(a,include_text,predicate):raise RuntimeError("State changed")
    try:dismiss_reviewed_overlay(a,frame,xiaomi_ad_overlay,ready,changed);assert False
    except RuntimeError:assert not a.actions
    print(json.dumps({"status":"PASS","mock_checks":15}))
def main():
    args=sys.argv[1:]
    if args==["--selftest"]:selftest();return
    if args==["--list"]:print(json.dumps(sorted(GOALS)));return
    if args==["--suite"]:goals=list(GOALS)
    elif len(args)==1 and args[0] in GOALS:goals=args
    else:sys.exit("Use --list, --selftest, --suite or one registered goal")
    rows=[]
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with rt.Session() as s:
            core=s.call("core")
            if not u.compatible(core) or not core.get("verified_edit") or not s.call("ping").get("pong"):raise RuntimeError("Core capability mismatch")
            for goal in goals:
                if (BASE/"visual-focus-pending.json").exists():break
                row=invoke(s.call,goal);rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
                if "uncertain" in row.get("reason","").lower():break
    print(json.dumps({"passed":sum(x["status"] in {"PASS","ALREADY_DONE"} for x in rows),"attempted":len(rows),"planned":len(goals)}),flush=True)
if __name__=="__main__":main()
