"""One command, finite regression groups; preserve actual vs mock evidence."""
import json,sys,subprocess,time,uuid,fcntl,os
from pathlib import Path
import ui_agent as u,universal_runtime as rt,autonomous_runtime as ar
BASE=u.BASE
MOCKS={
 "ui_agent":6,"vision_agent":9,"local_vision":5,"learned_ui":4,
 "recipe_runner":4,"graph_runner":6,"graph_learning":5,
 "universal_runtime":12,"adaptive_runtime":3,"visual_focus":6,
 "execution_engine":15,"autonomous_runtime":10,"multimodal_runtime":4,"goal_runtime":10,"exploration_runtime":9,"agent_gateway":68,"realtime_runtime":47,"reliability_runtime":5,"input_runtime":31,"unified_runtime":18,
}
def phase(folder,mode):
    path=folder/"checkpoint.json"
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input")
        if mode=="pilot":
            if path.exists():raise RuntimeError("Checkpoint exists")
            d=ar.new(ar.PLAN);ar.atomic(path,d)
        else:
            d=json.loads(path.read_text())
            if d["state"]!="PAUSED" or d["next"]!=5:raise RuntimeError("Resume state not verified")
        start=d["next"]
        with rt.Session() as s:
            core=s.call("core")
            if core.get("version")!="2.2.0-local" or not core.get("verified_edit") or not s.call("ping").get("pong"):raise RuntimeError("Core mismatch")
            d=ar.advance(d,path,lambda g:ar.run_goal(s.call,g),limit=5 if mode=="pilot" else 12)
        print(json.dumps({"state":d["state"],"verified":d["next"],"new_verified":d["next"]-start,"total":len(d["plan"])}),flush=True)
def run(folder,name,args,expected,kind,parser,timeout):
    t=time.monotonic()
    try:
        p=subprocess.run([sys.executable,*args],cwd=BASE,text=True,capture_output=True,timeout=timeout)
        objects=[]
        for line in p.stdout.splitlines():
            try:
                obj=json.loads(line)
                if isinstance(obj,dict):objects.append(obj)
            except ValueError:pass
        # The test programs return sanitized structured evidence, not screen text.
        ar.atomic(folder/(name+".json"),{"returncode":p.returncode,"records":objects})
        passed=parser(objects[-1]) if objects and p.returncode==0 else 0
        row={"group":name,"kind":kind,"passed":passed,"expected":expected,"status":"PASS" if passed==expected and p.returncode==0 else "FAIL","ms":round((time.monotonic()-t)*1000)}
        if name=="native_input":
            individual=[o for o in objects if "test" in o and o.get("status") in {"PASS","FAIL","UNVERIFIED","BLOCKED"}]
            row["observed_passed"]=sum(o["status"]=="PASS" for o in individual)
            row["observed_failed"]=sum(o["status"]!="PASS" for o in individual)
            row["not_run"]=max(0,expected-len(individual))
        if p.returncode:row["reason"]="Child process returned "+str(p.returncode)
        if row["status"]!="PASS":
            row["failures"]=[{k:o[k] for k in ("test","goal","status","reason") if k in o} for o in objects if o.get("status") in {"FAIL","UNVERIFIED","BLOCKED"}]
    except subprocess.TimeoutExpired:
        row={"group":name,"kind":kind,"passed":0,"expected":expected,"status":"UNCERTAIN","reason":"Timeout; stop live groups; no replay","ms":round((time.monotonic()-t)*1000)}
    except Exception as e:
        row={"group":name,"kind":kind,"passed":0,"expected":expected,"status":"FAIL","reason":str(e)[:120],"ms":round((time.monotonic()-t)*1000)}
    print(json.dumps(row,ensure_ascii=False),flush=True)
    return row
def main():
    folder=BASE/"acceptance-runs"/uuid.uuid4().hex
    folder.mkdir(parents=True,mode=0o700)
    t=time.monotonic();rows=[]
    def save():
        totals={}
        for kind in ("mock","live"):
            subset=[r for r in rows if r["kind"]==kind]
            totals[kind]={"passed":sum(r["passed"] for r in subset),"attempted_capacity":sum(r["expected"] for r in subset),"planned":sum(MOCKS.values()) if kind=="mock" else 102}
        d={"run":folder.name,"groups":rows,"totals":totals,"ms":round((time.monotonic()-t)*1000),"pending_input":(BASE/"visual-focus-pending.json").exists()}
        ar.atomic(folder/"report.json",d);ar.atomic(BASE/"batch-acceptance-last.json",d)
        return d
    for name,n in MOCKS.items():
        def parse(o,n=n):
            count=o.get("checks",o.get("mock_checks"))
            return n if o.get("status",o.get("selftest"))=="PASS" and count==n else 0
        rows.append(run(folder,name,[name+".py","--selftest"],n,"mock",parse,15))
    save()
    if any(r["status"]!="PASS" for r in rows) or (BASE/"visual-focus-pending.json").exists():
        print(json.dumps({"state":"STOP_BEFORE_LIVE","report":str(folder/"report.json")}),flush=True);return
    for name,args,count,parser,timeout in [
        ("realtime_live",["realtime_runtime.py","--suite"],8,lambda o:o.get("passed",0) if o.get("expected")==8 and o.get("state")=="PASS" else 0,65),
        ("native_input",["input_runtime.py","--suite"],12,lambda o:o.get("pass",0) if o.get("total")==12 and o.get("native_input_connection") else 0,60),
        ("accessibility_input",["input_runtime.py","--accessibility-suite"],5,lambda o:o.get("pass",0) if o.get("total")==5 and o.get("fixture_only") and o.get("native_input_connection")==False else 0,60),
        ("routed_input",["input_runtime.py","--routed-suite"],4,lambda o:o.get("passed",0) if o.get("expected")==4 and o.get("status")=="PASS" and o.get("fixture_only") and o.get("cleanup_verified") and o.get("native",-1)+o.get("fallback",-1)==4 else 0,60),
        ("gateway_input",["agent_gateway.py","--input-suite"],12,lambda o:o.get("passed",0) if o.get("status")=="PASS" and o.get("apps")==3 and o.get("expected")==12 and o.get("pending")==False and o.get("submitted")==False else 0,75),
        ("multimodal",["multimodal_runtime.py","--suite"],5,lambda o:o.get("pass",0) if o.get("total")==5 else min(o.get("pass",0),5),90),
        ("plan_pilot",["batch_acceptance.py","--phase",str(folder),"pilot"],5,lambda o:o.get("new_verified",0) if o.get("state")=="PAUSED" and o.get("verified")==5 else 0,100),
        ("plan_resume",["batch_acceptance.py","--phase",str(folder),"resume"],6,lambda o:o.get("new_verified",0) if o.get("state")=="DONE" and o.get("verified")==11 else 0,100),
        ("goal_runtime_live",["goal_runtime.py","--suite"],6,lambda o:o.get("passed",0) if o.get("expected")==6 else 0,100),
        ("exploration_live",["exploration_runtime.py","--suite"],7,lambda o:o.get("passed",0) if o.get("expected")==7 else 0,100),
        ("gateway_live",["agent_gateway.py","--suite"],10,lambda o:o.get("passed",0) if o.get("expected")==10 and o.get("state")=="DONE" and o.get("fixture_cleanup") and o.get("bound_file_verified") else 0,110),
        ("gateway_v61",["agent_gateway.py","--integration-suite"],11,lambda o:o.get("passed",0) if o.get("expected")==11 and o.get("state")=="DONE" and all(o.get("checks",{}).values()) else 0,90),
        ("gateway_practical",["agent_gateway.py","--practical-suite"],5,lambda o:o.get("passed",0) if o.get("expected")==5 and o.get("state")=="DONE" and o.get("fixture_cleanup") and o.get("bound_text_verified") and o.get("viewer_verified") and o.get("clipboard_changed")==False else 0,75),
        ("reliability_live",["reliability_runtime.py","--suite"],6,lambda o:o.get("passed",0) if o.get("expected")==6 and o.get("clipboard_changed")==False else 0,90),
    ]:
        row=run(folder,name,args,count,"live",parser,timeout);rows.append(row);save()
        if row["status"]=="UNCERTAIN" or (BASE/"visual-focus-pending.json").exists() or (name in {"plan_pilot","goal_runtime_live","exploration_live"} and row["status"]!="PASS"):break
    d=save()
    print(json.dumps({"state":"DONE" if all(r["status"]=="PASS" for r in rows) and d["totals"]["live"]["attempted_capacity"]==102 else "REVIEW_REQUIRED","totals":d["totals"],"elapsed_ms":d["ms"],"pending_input":d["pending_input"],"report":str(folder/"report.json")}),flush=True)
if __name__=="__main__":
    if len(sys.argv)==4 and sys.argv[1]=="--phase":
        folder=Path(sys.argv[2]).resolve()
        if folder.parent!=(BASE/"acceptance-runs").resolve() or sys.argv[3] not in {"pilot","resume"}:raise ValueError("Invalid phase")
        phase(folder,sys.argv[3])
    elif sys.argv[1:]==["--run"]:main()
    else:sys.exit("Use --run")
