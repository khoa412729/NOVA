#!/data/data/com.termux/files/usr/bin/python
import sys,json,subprocess,time,pathlib,fcntl,hashlib,tempfile
BASE=pathlib.Path(__file__).resolve().parent
def self_name():
    import os
    name=os.environ.get("NOVA_SELF_NAME")
    if not name:
        profile=BASE/"messenger.local.json"
        if profile.is_file(): name=json.loads(profile.read_text())["name"]
    if not isinstance(name,str) or not name.strip():
        raise RuntimeError("Configure the Messenger self display name")
    return name.strip()
ALLOWED={"focus-self","probe-self","ping","core","device","foreground","open-fixture","tree","find","click","focus","set-text","type-text","tap","long-press","swipe","scroll","pinch","key","wait","screenshot","prepare-self","draft-test","open-messenger","open-settings","read-self"}
def call(action,params=None):
    if action not in ALLOWED: raise ValueError("Action not allowed")
    args=["node",str(BASE/"droidpilot.cjs"),action]
    if params is not None: args.append(json.dumps(params,ensure_ascii=False))
    r=subprocess.run(args,capture_output=True,text=True,timeout=22)
    if r.returncode: raise RuntimeError(r.stderr.strip()[:240] or "Command failed")
    data=json.loads(r.stdout)
    if data.get("ok") is not True: raise RuntimeError("Unverified response")
    return data["data"]
def messenger_ready(invoke=call, sleep=time.sleep):
    """Bounded navigation, never touch another app after foreground loss."""
    if invoke("foreground").get("package")!="com.facebook.orca":
        invoke("open-messenger")
    def probe():
        for _ in range(8):
            try:
                if invoke("foreground").get("package")=="com.facebook.orca":
                    return invoke("probe-self")
            except Exception: pass
            sleep(.15)
        raise RuntimeError("Messenger foreground not stable")
    state=probe()
    for _ in range(2):
        if state.get("unique_self_row"): return state
        if not state.get("candidate_header"): raise RuntimeError("Unexpected Messenger screen")
        if invoke("foreground").get("package")!="com.facebook.orca": raise RuntimeError("Foreground changed")
        invoke("key",{"key":"back"})
        sleep(.2)
        state=probe()
    if not state.get("unique_self_row"): raise RuntimeError("Self row not verified")
    return state

def messenger_action(action,invoke=call,sleep=time.sleep):
    if action not in {"focus-self","draft-test","prepare-self"}: raise ValueError("Invalid Messenger action")
    messenger_ready(invoke,sleep)
    try:
        return invoke(action)
    except RuntimeError as e:
        # Only a known focus-verification failure is eligible for readback.
        # No retry of any draft mutation, transport timeout, or other uncertain operation.
        if action!="focus-self" or str(e)!="Composer focus not verified; no message sent": raise
        for _ in range(3):
            sleep(.2)
            if invoke("foreground").get("package")!="com.facebook.orca":
                raise RuntimeError("Foreground changed; recovery stopped") from e
            d=invoke("probe-self")
            if not d.get("candidate_header") or d.get("unique_self_row"):
                raise RuntimeError("Conversation changed; recovery stopped") from e
            if d.get("composer_focused") is True:
                return {"focused":True,"method":"late_readback","empty":d.get("empty_composer"),"sent":False,"recovered":True}
        if d.get("composer_candidates")!=1 or d.get("empty_composer") is not True: raise
        # One bounded retry of navigation/focus only; no typing or sending.
        messenger_ready(invoke,sleep)
        result=invoke("focus-self")
        if result.get("focused") is not True: raise RuntimeError("Focus not verified")
        return dict(result,recovered=True)

def run_batch(invoke=call):
    results=[]
    def step(name,action,params=None,check=lambda d:True):
        start=time.monotonic()
        try:
            d=messenger_action(action,invoke) if action in {"focus-self","draft-test"} else invoke(action,params)
            if not check(d): raise RuntimeError("Verification failed")
            results.append({"test":name,"status":"PASS","ms":round((time.monotonic()-start)*1000)})
            return d
        except Exception as e:
            results.append({"test":name,"status":"UNVERIFIED" if name=="messenger_draft_no_send" and "Cleanup not verified" in str(e) else "FAIL","reason":str(e)[:240]})
            raise
    def tree_has(node,text):
        return isinstance(node,dict) and (node.get("text")==text or any(tree_has(x,text) for x in node.get("children") or []))
    try:
        core=step("core_version","core",check=lambda d:d.get("version") in {"1.0.0-local","1.1.0-local"})
        step("ping","ping",check=lambda d:d.get("pong") is True)
        step("device_info","device",check=lambda d:d.get("sdk",0)>=30)
        step("open_fixture","open-fixture")
        time.sleep(.5)
        step("tree","tree",{"maxDepth":10},lambda d:tree_has(d.get("tree"),"POCO TEST LAB"))
        step("find_button","find",{"text":"POCO_TEST_BUTTON","maxResults":3},lambda d:d.get("count")==1)
        step("click_button","click",{"text":"POCO_TEST_BUTTON"})
        step("verify_click","wait",{"text":"POCO_CLICK_OK","timeout":2000},lambda d:d.get("found") is True)
        field=step("find_input","find",{"className":"android.widget.EditText","maxResults":3},lambda d:d.get("count")==1)
        b=field["elements"][0]["bounds"]
        step("focus_input","tap",{"x":(b["left"]+b["right"])/2,"y":(b["top"]+b["bottom"])/2,"duration":80})
        time.sleep(.25)
        step("unicode_input","set-text",{"text":"Kiểm thử tiếng Việt"})
        step("verify_unicode","focus",check=lambda d:d.get("element",{}).get("text")=="Kiểm thử tiếng Việt")
        step("append_text","type-text",{"text":" 123"})
        step("verify_append","focus",check=lambda d:d.get("element",{}).get("text")=="Kiểm thử tiếng Việt 123")
        step("clear_test_input","set-text",{"text":""})
        step("reopen_fixture","open-fixture")
        time.sleep(.5)
        step("screenshot_fixture","screenshot",{"quality":45},lambda d:d.get("width",0)>0 and len(d.get("image",""))>100)
        button=step("find_gesture_target","find",{"text":"POCO_TEST_BUTTON","maxResults":3},lambda d:d.get("count")==1)
        bounds=button["elements"][0]["bounds"]
        x=(bounds["left"]+bounds["right"])/2;y=(bounds["top"]+bounds["bottom"])/2
        step("tap_gesture","tap",{"x":x,"y":y,"duration":100})
        step("long_press","long-press",{"x":x,"y":y,"duration":700})
        step("verify_long_press","wait",{"text":"POCO_LONG_OK","timeout":2000},lambda d:d.get("found") is True)
        step("scroll","scroll",{"direction":"down","amount":600})
        step("navigation_back","key",{"key":"back"})
    except Exception: pass
    if results and results[0]["status"]=="PASS":
        try: step("fixture_file_roundtrip","ping",check=lambda d:file_test())
        except Exception: pass
        if any(x["test"]=="core_version" and x["status"]=="PASS" for x in results) and core.get("version")=="1.1.0-local":
            try: step("messenger_focus","focus-self",check=lambda d:d.get("focused") is True and d.get("sent") is False)
            except Exception: pass
        try: step("messenger_draft_no_send","draft-test",check=lambda d:d.get("draft_verified") is True and d.get("cleanup_verified") is True and d.get("sent") is False)
        except Exception: pass
    return {"status":"PASS" if results and results[0]["status"]=="PASS" and len(results)==(26 if core.get("version")=="1.1.0-local" else 25) and all(x["status"]=="PASS" for x in results) else "PARTIAL_OR_FAIL","results":results,"sent":False}
def file_test():
    with tempfile.TemporaryDirectory(dir=BASE) as d:
        p=pathlib.Path(d)/"fixture.txt"; p.write_text("POCO_TEST")
        q=pathlib.Path(d)/"copy.txt";q.write_bytes(p.read_bytes())
        return hashlib.sha256(p.read_bytes()).digest()==hashlib.sha256(q.read_bytes()).digest()
def selftest():
    assert file_test()
    assert "send" not in ALLOWED
    def bad(action,params=None): raise RuntimeError("simulated failure")
    r=run_batch(bad); assert r["status"]=="PARTIAL_OR_FAIL" and len(r["results"])==1 and not r["sent"]
    print(json.dumps({"status":"PASS","tests":["file_roundtrip","fail_closed","send_not_exposed"],"device_ui_tested":False}))
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]: selftest();sys.exit(0)
    if sys.argv[1:]!=["--batch"]: sys.exit("Use --selftest or --batch")
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        result=run_batch()
        print(json.dumps(result,ensure_ascii=False))
        sys.exit(0 if result["status"]=="PASS" else 1)
