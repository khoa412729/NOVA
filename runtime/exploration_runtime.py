"""Bounded exploration of public calculator pages and navigation-only checkpoint recovery."""
import json,sys,time,uuid,fcntl,hashlib
import ui_agent as u,universal_runtime as rt,adaptive_runtime as ad,execution_engine as ex,goal_runtime as gr,autonomous_runtime as ar
BASE=u.BASE
PKG="com.miui.calculator"
PREFIX=PKG+":id/"
SAFE={"length":"Độ dài","area":"Diện tích","time":"Thời gian"}
DB=BASE/"learned-conversion-routes.json"
CHECKPOINT=BASE/"exploration-checkpoint.json"
def state(f):
    if f.get("package")!=PKG or f.get("sensitive_fields_omitted") or f.get("truncated"):return None
    titles=[n.get("text") for n in f["nodes"] if n.get("view_id")==PREFIX+"action_bar_title"]
    units=sum(n.get("view_id")==PREFIX+"lyt_unit" and n.get("clickable") for n in f["nodes"])
    if len(titles)==1 and units>=2:
        return next((k for k,v in SAFE.items() if v==titles[0]),None)
    if titles:return None
    return "menu" if gr.state_of("calculator",f)=="conversion" else None
def discover(f):
    if state(f)!="menu":raise RuntimeError("Unknown menu")
    return [k for k,v in SAFE.items() if sum(n.get("text")==v and n.get("view_id")==PREFIX+"txv_title" for n in f["nodes"])==1]
def await_state(a,goal):
    for _ in range(10):
        time.sleep(.22)
        f=a.observe(True)
        if state(f)==goal:return f
    raise RuntimeError("Destination not verified")
def transition(a,goal):
    source=state(ad.stable(a))
    if source==goal:return {"status":"ALREADY_DONE","actions":0}
    if source in SAFE:
        a.act("back");await_state(a,"menu")
        if goal=="menu":return {"status":"PASS","actions":1}
        count=1
    elif source=="menu":count=0
    else:raise RuntimeError("Unknown screen; stopped")
    if goal not in SAFE:raise ValueError("Unknown target")
    if goal not in discover(ad.stable(a)):raise RuntimeError("Candidate absent")
    ex.navigate_control(a,lambda n:n.get("text")==SAFE[goal] and n.get("view_id")==PREFIX+"txv_title")
    await_state(a,goal)
    return {"status":"PASS","actions":count+1}
def open_menu(c):
    a=rt.open_app(PKG,c);f=ad.stable(a)
    if state(f) in SAFE:transition(a,"menu")
    elif state(f)!="menu":
        gr.tab_goal(c,"calculator.conversion");a=rt.open_app(PKG,c)
    if state(ad.stable(a))!="menu":raise RuntimeError("Menu not verified")
    return a
def learn(c):
    a=open_menu(c)
    found=discover(ad.stable(a))
    if set(found)!=set(SAFE):raise RuntimeError("Approved candidate set incomplete")
    db=json.loads(DB.read_text()) if DB.exists() else {"version":1,"package":PKG,"edges":{}}
    if db["package"]!=PKG:raise RuntimeError("Route db mismatch")
    rows=[]
    for goal in found:
        if transition(a,goal)["status"]!="PASS" or transition(a,"menu")["status"]!="PASS":raise RuntimeError("Roundtrip not verified")
        for edge in ("menu->"+goal,goal+"->menu"):
            rec=db["edges"].setdefault(edge,{"verified_count":0});rec["verified_count"]+=1;rec["last_verified"]=int(time.time())
        ar.atomic(DB,db)
        rows.append({"test":"learn_"+goal,"status":"PASS","edges":2})
    return rows
def validate(d):
    goals=d.get("plan")
    if not isinstance(goals,list) or not 1<=len(goals)<=5 or any(g not in SAFE and g!="menu" for g in goals):raise RuntimeError("Invalid goals")
    if d["digest"]!=ar.digest(goals) or d["next"]!=len(d["results"]) or not 0<=d["next"]<=len(goals):raise RuntimeError("Invalid checkpoint")
    if any(r["goal"]!=goals[i] or r["status"] not in {"PASS","ALREADY_DONE","RECOVERED"} for i,r in enumerate(d["results"])):raise RuntimeError("Invalid results")
    if d["state"] not in {"READY","PAUSED","IN_FLIGHT","DONE","BLOCKED"}:raise RuntimeError("Invalid state")
    if d["state"]=="IN_FLIGHT" and (d["next"]>=len(goals) or d.get("active")!=goals[d["next"]]):raise RuntimeError("Invalid active step")
    if d["state"]=="DONE" and d["next"]!=len(goals):raise RuntimeError("Incomplete done")
def new(goals):
    d={"id":uuid.uuid4().hex,"plan":goals,"digest":ar.digest(goals),"next":0,"results":[],"state":"READY"}
    validate(d);return d
def complete(d,row,path):
    d["results"].append(row);d["next"]+=1;d.pop("active",None)
    d["state"]="DONE" if d["next"]==len(d["plan"]) else "READY"
    ar.atomic(path,d)
def recover(d,path,observe):
    validate(d)
    if d["state"]!="IN_FLIGHT":raise RuntimeError("No uncertain navigation step")
    target=d["active"]
    if observe()!=target:raise RuntimeError("Destination not verified; no replay")
    complete(d,{"goal":target,"status":"RECOVERED","actions":0},path)
    return d
def run_plan(a,d,path):
    validate(d)
    if d["state"] in {"BLOCKED","IN_FLIGHT"}:raise RuntimeError("Review or readback required")
    db=json.loads(DB.read_text())
    if db.get("package")!=PKG:raise RuntimeError("Wrong routes")
    while d["next"]<len(d["plan"]):
        target=d["plan"][d["next"]]
        source=state(ad.stable(a))
        if source not in set(SAFE)|{"menu"}:raise RuntimeError("Unknown state")
        edges=[]
        if source!=target:
            if source!="menu":edges.append(source+"->menu")
            if target!="menu":edges.append("menu->"+target)
        if any(db["edges"].get(edge,{}).get("verified_count",0)<1 for edge in edges):raise RuntimeError("Unverified path")
        d["state"]="IN_FLIGHT";d["active"]=target;ar.atomic(path,d)
        row=transition(a,target)
        complete(d,{"goal":target,**row},path)
    return d
def selftest():
    import tempfile
    base={"package":PKG,"nodes":[{"text":"Độ dài","view_id":PREFIX+"action_bar_title"},{"view_id":PREFIX+"lyt_unit","clickable":True},{"view_id":PREFIX+"lyt_unit","clickable":True}]}
    assert state(base)=="length"
    assert state({**base,"package":"other"}) is None
    assert state({**base,"truncated":True}) is None
    assert state({**base,"nodes":base["nodes"][:2]}) is None
    try:new(["send"]);assert False
    except RuntimeError:pass
    with tempfile.TemporaryDirectory(dir=BASE) as folder:
        from pathlib import Path
        p=Path(folder)/"test.json"
        d=new(["length","menu"]);d["state"]="IN_FLIGHT";d["active"]="length";ar.atomic(p,d)
        try:recover(d,p,lambda:"area");assert False
        except RuntimeError:assert d["next"]==0
        recover(d,p,lambda:"length");assert d["next"]==1 and d["results"][0]["actions"]==0
        try:recover(d,p,lambda:"length");assert False
        except RuntimeError:pass
        d["plan"][1]="time"
        try:validate(d);assert False
        except RuntimeError:pass
    print(json.dumps({"status":"PASS","checks":9,"mock":True}))
def suite():
    rows=[]
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input")
        if CHECKPOINT.exists() and json.loads(CHECKPOINT.read_text())["state"]!="DONE":raise RuntimeError("Unresolved exploration checkpoint")
        with rt.Session() as s:
            if s.call("core").get("version")!="2.2.0-local" or not s.call("ping").get("pong"):raise RuntimeError("Core mismatch")
            rows=learn(s.call)
            for row in rows:print(json.dumps(row),flush=True)
            a=open_menu(s.call)
            # Controlled interrupted-receipt test. Real navigation, then readback only.
            d=new(["length","area","time","menu"]);d["state"]="IN_FLIGHT";d["active"]="length";ar.atomic(CHECKPOINT,d)
            transition(a,"length")
            d=recover(json.loads(CHECKPOINT.read_text()),CHECKPOINT,lambda:state(ad.stable(a)))
            row={"test":"readback_recovery","status":"PASS","actions_replayed":0};rows.append(row);print(json.dumps(row),flush=True)
            d=run_plan(a,d,CHECKPOINT)
            for rec in d["results"][1:]:
                row={"test":"replay_"+rec["goal"],"status":rec["status"],"actions":rec["actions"]};rows.append(row);print(json.dumps(row),flush=True)
    rt.receipt(rows)
    print(json.dumps({"passed":sum(r["status"] in {"PASS","ALREADY_DONE"} for r in rows),"expected":7,"learned_edges":6,"scope":"three approved converter pages; no arbitrary exploration"}),flush=True)
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest()
    elif sys.argv[1:]==["--suite"]:suite()
    else:sys.exit("Use --selftest or --suite")
