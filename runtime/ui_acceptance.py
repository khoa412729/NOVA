#!/data/data/com.termux/files/usr/bin/python
"""Bounded post-install smoke tests. No real message send, deletion or clipboard mutation."""
import ui_agent as u,json,time,fcntl
results=[]
def check(name,fn):
    t=time.monotonic()
    try:
        d=fn()
        if d is False:raise RuntimeError("Verification failed")
        results.append({"test":name,"status":"PASS","ms":round((time.monotonic()-t)*1000)})
        return d
    except Exception as e:
        results.append({"test":name,"status":"FAIL","reason":str(e)[:160]})
        return None
def need(v):
    if not v:raise RuntimeError("Prerequisite not verified")
    return v
with open(u.BASE/"workflow.lock","a") as lock:
    fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    core=check("core",lambda: u.invoke("core").get("general_ui") is True)
    apps=check("discover_apps",lambda: need(u.invoke("apps").get("apps"))) if core else []
    if apps:
        # Open an ordinary Settings window only, without changing its settings.
        a=u.Agent("com.android.settings")
        check("open_settings",a.open)
        check("observe_settings",lambda:need(a.observe(False).get("nodes")))
        check("already_open_no_relaunch",lambda:u.invoke("ui-open",{"package":a.pkg}).get("already_open") is True)
        def denied():
            try:u.invoke("observe",{"package":"com.invalid.not_an_app","include_text":False})
            except RuntimeError:return True
            return False
        check("wrong_app_denied",denied)
        def stale():
            try:u.invoke("act",{"package":a.pkg,"snapshot":"invalid","action":"back","effect":"navigate"})
            except RuntimeError:return True
            return False
        check("stale_snapshot_denied",stale)
        def screenshot():
            frame=a.observe(False)
            d=u.invoke("window-shot",{"package":a.pkg,"snapshot":frame["snapshot"]})
            return d.get("width",0)>0 and len(d.get("image",""))>100
        check("window_screenshot",screenshot)
        def gallery():
            # Prefer known gallery/file app package; never open a specific private file.
            candidates=[x for x in apps if x.get("package") in {"com.miui.gallery","com.google.android.apps.photos","com.mi.android.globalFileexplorer","com.mi.android.fileexplorer","com.google.android.documentsui","com.android.documentsui","com.google.android.apps.nbu.files"}]
            if not candidates:return "NOT_INSTALLED"
            return need(u.Agent(candidates[0]["package"]).open().get("nodes"))
        result=check("gallery_or_files_open",gallery)
        if result=="NOT_INSTALLED":results[-1]["status"]="SKIP"
print(json.dumps({"results":results,"no_send_or_delete":True},ensure_ascii=False))
