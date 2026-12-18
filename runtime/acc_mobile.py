#!/usr/bin/env python3
"""Local ACC adapter: bounded requests; durable receipts; never retry uncertain effects."""
import json,sys,re,sqlite3,time,pathlib,hashlib,statistics,tempfile
import workflow,ui_agent
BASE=pathlib.Path(__file__).resolve().parent
CONTRACT=ui_agent.ACC_CONTRACT
ACTIONS=frozenset(CONTRACT["actions"])

def capabilities(core=None):
    data={k:CONTRACT[k] for k in ("agent","actions","mode","acc_registered","generic_ui_registered",
                                 "health_scope","live_send","retry_side_effects","supported_protocols")}
    data["release"]=core.get("version") if core else None
    data["version_code"]=core.get("version_code") if core else None
    data["protocol"]=core.get("protocol") if core else None
    return data

def dispatch(req,db,invoke=workflow.call):
    if not isinstance(req,dict) or set(req)!=set(CONTRACT["request_fields"]):
        raise ValueError("Expected id and action only")
    rid,action=req["id"],req["action"]
    if not isinstance(rid,str) or not re.fullmatch(r"[A-Za-z0-9_-]{8,80}",rid) or not isinstance(action,str) or action not in ACTIONS:
        raise ValueError("Invalid request")
    fp=hashlib.sha256(json.dumps(req,sort_keys=True).encode()).hexdigest()
    db.execute("CREATE TABLE IF NOT EXISTS receipts(id TEXT PRIMARY KEY,fp TEXT NOT NULL,status TEXT NOT NULL,result TEXT)")
    db.commit()
    db.execute("BEGIN IMMEDIATE")
    row=db.execute("SELECT fp,status,result FROM receipts WHERE id=?",(rid,)).fetchone()
    if row:
        db.commit()
        if row[0]!=fp: raise ValueError("Request ID reused for different action")
        if row[2]: return dict(json.loads(row[2]),replayed=True)
        return {"id":rid,"status":"UNCERTAIN","retry":False,"replayed":True}
    db.execute("INSERT INTO receipts VALUES(?,?,?,NULL)",(rid,fp,"RUNNING"));db.commit()
    start=time.monotonic()
    try:
        if action=="health":
            if invoke is workflow.call:
                from universal_runtime import Session
                with Session() as session:
                    core=session.call("core")
                    ping=session.handshake
            else:
                core=invoke("core");ping=invoke("ping")
            if not ui_agent.compatible(core) or ping.get("pong") is not True:
                raise RuntimeError("Health verification failed")
            data={"core":core,"pong":True,"scope":CONTRACT["health_scope"],**capabilities(core)}
        else:
            data=workflow.messenger_action(action,invoke) if invoke is workflow.call and action in {"focus-self","draft-test","prepare-self"} else invoke(action)
        out={"id":rid,"status":"PASS","data":data}
    except Exception as e:
        reason=str(e)[:180]
        status="UNVERIFIED" if "Cleanup not verified" in reason else "ERROR"
        out={"id":rid,"status":status,"reason":reason,"retry":False}
    out["elapsed_ms"]=round((time.monotonic()-start)*1000)
    out["sent"]=False
    db.execute("UPDATE receipts SET status=?,result=? WHERE id=?",(out["status"],json.dumps(out,ensure_ascii=False),rid));db.commit()
    return out
def selftest():
    count=[0]
    def fake(a,p=None):
        count[0]+=1
        return {"version":"1.0.0-local","protocol":1} if a=="core" else {"pong":True}
    db=sqlite3.connect(":memory:")
    r={"id":"test_0001","action":"health"}
    assert dispatch(r,db,fake)["status"]=="PASS"
    assert dispatch(r,db,fake)["replayed"] and count[0]==2
    try: dispatch({"id":r["id"],"action":"prepare-self"},db,fake);assert False
    except ValueError: pass
    try: dispatch({"id":"test_0002","action":"send"},db,fake);assert False
    except ValueError: pass
    def bad(a,p=None): raise RuntimeError("Cleanup not verified; no send")
    assert dispatch({"id":"test_0003","action":"draft-test"},db,bad)["status"]=="UNVERIFIED"
    assert dispatch({"id":"test_0003","action":"draft-test"},db,fake)["replayed"] and count[0]==2
    q={"id":"test_0004","action":"prepare-self"}
    fp=hashlib.sha256(json.dumps(q,sort_keys=True).encode()).hexdigest()
    db.execute("INSERT INTO receipts VALUES(?,?,?,NULL)",(q["id"],fp,"RUNNING"));db.commit()
    assert dispatch(q,db,fake)["status"]=="UNCERTAIN" and count[0]==2
    print(json.dumps({"status":"PASS","checks":7,"simulated":True}))
def benchmark(n=20):
    samples=[];fail=0
    for i in range(n):
        t=time.monotonic()
        try:
            assert workflow.call("ping").get("pong") is True
            samples.append(round((time.monotonic()-t)*1000))
        except Exception: fail+=1
    out={"attempts":n,"pass":len(samples),"fail":fail,"scope":"POCO CLI to APK, including Node startup"}
    if samples:out.update(min_ms=min(samples),median_ms=statistics.median(samples),max_ms=max(samples),mean_ms=round(statistics.mean(samples),1))
    print(json.dumps(out))
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]: selftest()
    elif sys.argv[1:]==["--benchmark"]: benchmark()
    elif sys.argv[1:]==["--request"]:
        import fcntl
        req=json.load(sys.stdin)
        with open(BASE/"workflow.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with sqlite3.connect(BASE/CONTRACT["receipt_storage"],timeout=3) as db:
                print(json.dumps(dispatch(req,db),ensure_ascii=False))
    else:sys.exit("Use --selftest, --benchmark or --request")
