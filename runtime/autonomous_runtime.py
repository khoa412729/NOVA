"""Finite local plans; verified checkpoints and reviewed-route evidence, not an unattended agent."""
import json,sys,os,time,uuid,hashlib,fcntl
from pathlib import Path
import ui_agent as u,universal_runtime as rt,execution_engine as ex
BASE=u.BASE
EXTRA={ "settings.wifi":lambda c:ex.settings(c,"wifi"),
        "settings.bluetooth":lambda c:ex.settings(c,"bluetooth"),
        "settings.home":lambda c:ex.settings(c,"home")}
GOALS={**ex.GOALS,**EXTRA}
PLAN=("settings.home","settings.wifi","settings.bluetooth","settings.about","gallery.collections","files.find_fixture","messenger.draft_qa","input.google_files","input.xiaomi_files","input.filemanager_plus","input.chrome")
def atomic(path,d):
    tmp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    with tmp.open("x") as f:
        json.dump(d,f,ensure_ascii=False,indent=2);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
    fd=os.open(path.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
def run_independent_pipeline(items,produce,consume,*,workers=1,on_error=None):
    """Overlap producer and consumer work; failures do not cancel independent items.
    Producer returns the payload for its consumer, or None if not ready.
    The caller owns persistent receipts, resume and verification semantics.
    """
    from concurrent.futures import ThreadPoolExecutor
    results=[];futures=[]
    def failed(stage,item,error):
        results.append({"item":item,"stage":stage,"error":str(error)})
        if on_error:on_error(stage,item,error)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for item in items:
            try:
                payload=produce(item)
                if payload is not None:futures.append((item,pool.submit(consume,item,payload)))
            except Exception as error:failed("produce",item,error)
        for item,future in futures:
            try:results.append({"item":item,"stage":"consume","result":future.result()})
            except Exception as error:failed("consume",item,error)
    return results

def owner_count(name,default=None):
    raw=os.environ.get("POCO_"+name)
    if raw is None:return default
    n=int(raw)
    if n<1:raise ValueError("Owner count must be positive")
    return n
def validate(goals):
    if not isinstance(goals,(tuple,list)) or not goals or (owner_count("MAX_GOALS") is not None and len(goals)>owner_count("MAX_GOALS")) or any(g not in GOALS for g in goals):raise ValueError("Unsupported plan")
    return list(goals)
def digest(goals):
    return hashlib.sha256(json.dumps(goals,separators=(",",":")).encode()).hexdigest()
def new(goals):
    goals=validate(goals)
    return {"version":1,"id":uuid.uuid4().hex,"plan":goals,"digest":digest(goals),"next":0,"state":"READY","results":[]}
def check(d):
    validate(d["plan"])
    if d["digest"]!=digest(d["plan"]) or d["next"]!=len(d["results"]) or not 0<=d["next"]<=len(d["plan"]):raise RuntimeError("Checkpoint invalid")
    if any(row.get("goal")!=d["plan"][i] or row.get("status") not in {"PASS","ALREADY_DONE"} for i,row in enumerate(d["results"])):raise RuntimeError("Checkpoint result invalid")
    if d["state"] not in {"READY","PAUSED","DONE","BLOCKED","IN_FLIGHT"}:raise RuntimeError("Invalid checkpoint state")
    if d["state"]=="DONE" and d["next"]!=len(d["plan"]):raise RuntimeError("Incomplete final state")
def run_goal(c,goal):
    if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input recovery")
    if goal in ex.GOALS:return ex.invoke(c,goal)
    t=time.monotonic()
    try:
        d=EXTRA[goal](c)
        row={"goal":goal,"status":d["status"] if d["status"] in {"PASS","ALREADY_DONE"} else "UNVERIFIED","details":d}
    except Exception as e:row={"goal":goal,"status":"UNVERIFIED","reason":str(e)[:160]}
    row["ms"]=round((time.monotonic()-t)*1000);rt.receipt([row]);return row
def advance(d,path,runner,limit=None,budget=None):
    import math
    if limit is None:limit=owner_count("MAX_GOALS",len(d["plan"]))
    if budget is None:budget=float(os.environ.get("POCO_BUDGET_SECONDS",90))
    if type(limit) is not int or limit<1 or not math.isfinite(budget) or budget<=0:raise ValueError("Invalid execution budget")
    check(d)
    if d["state"] in {"IN_FLIGHT","BLOCKED"}:raise RuntimeError("Uncertain or failed step; explicit review required; no replay")
    if d["state"]=="DONE":return d
    start=time.monotonic();count=0
    while d["next"]<len(d["plan"]) and count<limit and time.monotonic()-start<budget:
        g=d["plan"][d["next"]]
        d["state"]="IN_FLIGHT";d["active"]=g;atomic(path,d)
        row=runner(g)
        if row.get("goal")!=g or row.get("status") not in {"PASS","ALREADY_DONE"}:
            d["state"]="BLOCKED";d["failure"]=row;atomic(path,d)
            print(json.dumps(row,ensure_ascii=False),flush=True);return d
        d["results"].append(row);d["next"]+=1;count+=1
        d.pop("active",None);d["state"]="READY";atomic(path,d)
        print(json.dumps(row,ensure_ascii=False),flush=True)
    d["state"]="DONE" if d["next"]==len(d["plan"]) else "PAUSED"
    atomic(path,d);return d
def learn(d,path):
    """Record evidence for existing reviewed routes, no new automatic actions."""
    check(d)
    db=json.loads(path.read_text()) if path.exists() else {"version":1,"runs":[],"edges":{}}
    if d["id"] in db["runs"]:return db
    g=json.loads((BASE/"recipes/settings-graph.json").read_text())
    permitted={x["from"]+"->"+x["to"] for x in g["edges"]}
    for row in d["results"]:
        if row["goal"].startswith("settings.") and row["status"]=="PASS":
            for edge in row.get("details",{}).get("transitions",[]):
                if edge not in permitted:raise RuntimeError("Unknown transition")
                entry=db["edges"].setdefault(edge,{"verified_count":0,"last_verified":0})
                entry["verified_count"]+=1;entry["last_verified"]=int(time.time())
    db["runs"].append(d["id"]);atomic(path,db);return db
def selftest():
    import tempfile
    with tempfile.TemporaryDirectory(dir=BASE) as tmp:
        p=Path(tmp)/"checkpoint.json"
        calls=[]
        def fake(g):
            calls.append(g);return {"goal":g,"status":"PASS"}
        d=new(["settings.home","settings.about"])
        atomic(p,d);d=advance(d,p,fake,limit=1);assert d["state"]=="PAUSED" and d["next"]==1
        d=advance(json.loads(p.read_text()),p,fake);assert d["state"]=="DONE" and len(calls)==2
        advance(d,p,fake);assert len(calls)==2
        d=new(["settings.home"]);d=advance(d,p,lambda g:{"goal":g,"status":"UNVERIFIED"});assert d["state"]=="BLOCKED"
        try:advance(d,p,fake);assert False
        except RuntimeError:pass
        d=new(["settings.home"]);d["state"]="IN_FLIGHT"
        try:advance(d,p,fake);assert False
        except RuntimeError:pass
        d=new(["settings.home"]);d["plan"]=["settings.about"]
        try:check(d);assert False
        except RuntimeError:pass
        try:new(["send"]);assert False
        except ValueError:pass
        d=new(["settings.home"])
        try:advance(d,p,lambda g:(_ for _ in ()).throw(RuntimeError("simulated interruption")));assert False
        except RuntimeError:assert json.loads(p.read_text())["state"]=="IN_FLIGHT"
        assert len(calls)==2
    print(json.dumps({"selftest":"PASS","checks":10,"scope":"mock checkpoint and fail-stop logic"}),flush=True)
def main():
    args=sys.argv[1:]
    if args==["--selftest"]:selftest();return
    if args not in (["--pilot"],["--resume"]):sys.exit("Use --pilot, --resume or --selftest")
    path=BASE/"autonomous-checkpoint.json"
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input")
        if args==["--pilot"]:
            if path.exists() and json.loads(path.read_text())["state"]!="DONE":raise RuntimeError("Existing unfinished plan; review or resume")
            d=new(PLAN);atomic(path,d)
        else:d=json.loads(path.read_text())
        with rt.Session() as s:
            core=s.call("core")
            if not u.compatible(core) or not core.get("verified_edit") or not s.call("ping").get("pong"):raise RuntimeError("Core mismatch")
            d=advance(d,path,lambda g:run_goal(s.call,g),limit=5 if args==["--pilot"] else None)
        db=learn(d,BASE/"route-evidence.json")
        print(json.dumps({"plan_id":d["id"],"state":d["state"],"verified":d["next"],"total":len(d["plan"]),"reviewed_edges_with_evidence":len(db["edges"]),"no_background_worker":True}),flush=True)
if __name__=="__main__":main()
