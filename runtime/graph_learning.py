#!/usr/bin/env python3
"""Learn explicitly reviewed navigation edges, not arbitrary actions."""
import ui_agent as u,graph_runner as gr,recipe_runner as rr
import json,time,sys,fcntl,copy
from autonomous_runtime import atomic,digest
BASE=u.BASE
GRAPH=BASE/"recipes/settings-graph.json"
def extend(g,name,markers,source,target):
    if name in g["states"] or source not in g["states"] or len(markers)<2 or len(set(markers))!=len(markers):
        raise ValueError("Invalid state proposal")
    q=copy.deepcopy(g)
    q["states"][name]=markers
    q["edges"] += [{"from":source,"to":name,"action":"click","target":target},{"from":name,"to":source,"action":"back"}]
    return q
def await_state(q,a,expected):
    for _ in range(6):
        time.sleep(.25)
        f=a.observe(True)
        if gr.state_of(q,f)==expected:return f
    raise RuntimeError("Transition not verified")
def verify(q,a,name,source,target):
    # Accept either observed endpoint. No speculative taps or unknown screens.
    f=a.observe(True)
    state=gr.state_of(q,f)
    if state==name:
        a.act("back");f=await_state(q,a,source)
    elif state!=source:raise RuntimeError("Unexpected starting state")
    for attempt in range(2):
        try:
            a.act("click",rr.target_node(f,target))
            break
        except RuntimeError as e:
            if attempt or str(e)!="Node changed; observe again":raise
            f=a.observe(True)
            if gr.state_of(q,f)!=source:raise RuntimeError("Source changed; stopped")
    await_state(q,a,name)
    a.act("back");await_state(q,a,source)
    return {"verified_edges":[source+"->"+name,name+"->"+source],"status":"PASS"}
def commit(path,g,q,receipt):
    added=q["edges"][len(g["edges"]):]
    evidence=[edge["from"]+"->"+edge["to"] for edge in added]
    if (receipt.get("status")!="PASS" or len(added)!=2 or receipt.get("verified_edges")!=evidence or
        q["edges"][:len(g["edges"])]!=g["edges"] or q.get("package")!=g.get("package")):
        raise ValueError("Unverified candidate")
    if json.loads(path.read_text())!=g:raise RuntimeError("Graph changed")
    atomic(path,q)

def record_transitions(path,graph,run,result):
    """Merge only observed graph edges, retaining the previous route evidence format."""
    if result.get("status")!="PASS" or not result.get("transitions"):return
    known={e["from"]+"->"+e["to"] for e in graph["edges"]}
    if not set(result["transitions"])<=known:raise RuntimeError("Unknown transition")
    db=json.loads(path.read_text()) if path.exists() else {"version":1,"runs":[],"edges":{}}
    if run in db["runs"]:return
    now=int(time.time())
    for edge in result["transitions"]:
        row=db["edges"].setdefault(edge,{"verified_count":0})
        row.update(verified_count=row["verified_count"]+1,last_verified=now)
    db["runs"].append(run)
    db["package"]=graph["package"]
    db["graph_digest"]=digest(graph)
    atomic(path,db)

def selftest():
    g={"states":{"home":["H"]},"edges":[]}
    q=extend(g,"new",["A","B"],"home","Open")
    assert len(q["edges"])==2 and len(g["edges"])==0
    assert gr.state_of(q,{"nodes":[{"text":"A"},{"text":"B"}]})=="new"
    assert gr.state_of(q,{"nodes":[{"text":"A"}]}) is None
    try:extend(g,"home",["A","B"],"home","Open");assert False
    except ValueError:pass
    try:commit(GRAPH,g,q,{"status":"FAIL"});assert False
    except ValueError:pass
    print(json.dumps({"status":"PASS","checks":5,"mock":True}))
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest();sys.exit(0)
    if sys.argv[1:]!=["learn-bluetooth"]:sys.exit("Use learn-bluetooth or --selftest")
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        g=json.loads(GRAPH.read_text())
        q=extend(g,"bluetooth",["Bluetooth","Tên thiết bị","Cài đặt bổ sung"],"home","Bluetooth")
        a=u.Agent(g["package"])
        receipt=verify(q,a,"bluetooth","home","Bluetooth")
        commit(GRAPH,g,q,receipt)
        print(json.dumps({"learned":receipt,"states":len(q["states"]),"edges":len(q["edges"])},ensure_ascii=False),flush=True)
        t=time.monotonic();out=gr.run(q,a,"bluetooth");out["ms"]=round((time.monotonic()-t)*1000)
        print(json.dumps({"replay":out}),flush=True)
