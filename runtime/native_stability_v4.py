"""Native stability acceptance, explicit test fixture only; no send or external edits."""
import fcntl, json, time, uuid, sys, hashlib, os
from pathlib import Path
import input_runtime as ir, universal_runtime as rt, ui_agent as u, workflow
BASE=u.BASE
PLAN=(("fresh_fixture",20),("switch_app",30),("recreate_connection",20),("focus_selection",20),("recovery",10))
# "recovery" exercises leaving/reentering and the verified router. It is
# not a fault-injection result unless device counters show a real recovery.
COUNTERS=("input_starts","input_finishes","input_selection_events","native_null_reads","native_mismatch_reads","native_rebind_requests","native_recovered","native_preflight_failures","native_dispatches","native_postread_failures")
def cases():
    return [(kind,i) for kind,n in PLAN for i in range(n)]
def core(s):
    d=s.call("core")
    if d.get("native_input_lifecycle_revision")!=4:raise RuntimeError("Install lifecycle revision 4 first")
    if any(type(d.get(k)) is not int for k in COUNTERS):raise RuntimeError("Native diagnostics unavailable")
    return {k:d[k] for k in COUNTERS}
def fixture(s):
    workflow.call("open-fixture",{"input_lab":True})
    a=u.Agent(ir.FIXTURE,s.call)
    rt.settled_window(a,True,lambda f:any(n.get("text")=="POCO TEST LAB" for n in f["nodes"]) and sum(n.get("editable") and n.get("hint")==ir.HINT for n in f["nodes"])==1)
    return ir.Editor(a,ir.HINT,require_fixture=True)
def switch(s):
    # Settings/Calculator navigation only; no external editor mutations.
    a=rt.open_app("com.miui.calculator",s.call)
    if s.call("ui-current").get("package")!=a.pkg:raise RuntimeError("Switch not verified")
def one(s,kind,index,e):
    if kind in ("switch_app","recreate_connection","recovery"):
        switch(s)
    if kind!="focus_selection" or e is None:
        e=fixture(s)
    n=e.focus()
    if ir.value(n)!="":raise RuntimeError("Unexpected fixture content")
    original="Dòng 1 😀\nDòng 2"
    text="Hàng" if index%2==0 else "Việt"
    target=text+original[4:]
    pending=BASE/"visual-focus-pending.json"
    with pending.open("x") as f:
        json.dump({"purpose":"native_stability_fixture","package":ir.FIXTURE,"window":e.window,"original_sha256":hashlib.sha256(original.encode()).hexdigest(),"target_sha256":hashlib.sha256(target.encode()).hexdigest()},f);f.flush();os.fsync(f.fileno())
    try:
        e.replace(original,expected="")
        e.select(0,4)
        # Native-only verdict: the fallback is not counted as native success.
        result=e.commit(text,target)
        n=e.observe()
        if result.get("native_readback_verified") is not True or result.get("accessibility_readback_verified") is not True or ir.value(n)!=target:
            raise RuntimeError("Native dual readback not verified")
        if n.get("selection_start")!=ir.utf16_length(text) or n.get("selection_end")!=ir.utf16_length(text):raise RuntimeError("Cursor mismatch")
        return e
    finally:
        n=e.observe();v=ir.value(n)
        if v not in ("",original,target):raise RuntimeError("Unknown fixture content; no cleanup")
        if v:e.replace("",expected=v)
        if ir.value(e.observe())!="":raise RuntimeError("Cleanup not verified")
        pending.unlink()
def main(limit=100):
    rows=[];start=time.monotonic();e=None
    folder=BASE/"acceptance-runs"/("native-v4-"+uuid.uuid4().hex);folder.mkdir(mode=0o700,parents=True)
    report=folder/"report.json";pending=BASE/"visual-focus-pending.json"
    def save(out):
        tmp=report.with_suffix(".tmp")
        with tmp.open("w") as f:json.dump(out,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
        os.replace(tmp,report)
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if pending.exists():raise RuntimeError("Pending input recovery")
        with rt.Session() as s:
            initial=core(s)
            for kind,i in cases()[:limit]:
                before=core(s);t=time.monotonic()
                row={"group":kind,"index":i+1,"status":"FAIL"}
                try:e=one(s,kind,i,e);row["status"]="PASS"
                except Exception as err:row["reason"]=str(err)[:150];e=None
                try:after=core(s);row["delta"]={k:after[k]-before[k] for k in COUNTERS}
                except Exception:row["reason"]="Core verification unavailable";row["status"]="FAIL";after=before
                row["ms"]=round((time.monotonic()-t)*1000);rows.append(row)
                save({"status":"RUNNING","planned":limit,"rows":rows})
                if i==0 or (i+1)%5==0 or row["status"]!="PASS":print(json.dumps(row,ensure_ascii=False),flush=True)
                if pending.exists() or row["status"]!="PASS":break
            final=core(s)
    passed=sum(x["status"]=="PASS" for x in rows)
    delta={k:final[k]-initial[k] for k in COUNTERS}
    # Count only real native commits; cannot claim recovery fault-injection
    # or complete acceptance if fewer than 100 cycles were exercised.
    out={"status":"PASS" if passed==limit==100 and delta["native_dispatches"]==100 and not pending.exists() else "PARTIAL" if passed==limit and not pending.exists() else "REVIEW_REQUIRED","planned":limit,"attempted":len(rows),"passed":passed,"native_dispatches":delta["native_dispatches"],"recovery_observed":delta["native_recovered"],"fault_injection":False,"counters":delta,"rows":rows,"pending":pending.exists(),"ms":round((time.monotonic()-start)*1000)}
    save(out);print(json.dumps({k:v for k,v in out.items() if k!="rows"},ensure_ascii=False),flush=True)
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:
        assert len(cases())==100 and len(set(cases()))==100
        assert sum(k=="switch_app" for k,i in cases())==30
        assert sum(k=="focus_selection" for k,i in cases())==20
        assert cases()[0]==("fresh_fixture",0) and cases()[-1]==("recovery",9)
        print(json.dumps({"status":"PASS","checks":4,"scope":"plan structure only"}))
    elif sys.argv[1:]==["--run"]:main()
    elif sys.argv[1:]==["--pilot"]:main(5)
    else:raise SystemExit("Use --selftest, --pilot or --run")
