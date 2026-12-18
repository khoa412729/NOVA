"""v7.1 candidate: durable goal execution over finite reviewed capabilities.
A goal describes ordered, independently verified milestones, not fixed routes.
Runtime selects tools from fresh observations. No arbitrary click API,
external submission, persistent raw UI content, or uncertain-action replay."""
import hashlib,json,os,time,uuid
from pathlib import Path
import unified_runtime as ur,agent_gateway as gw,adaptive_navigation as nav,autonomous_runtime as ar
BASE=ur.BASE
VERSION="7.1-rc1"
MAX_GOALS=gw.owner_count("MAX_GOALS")
# Existing reviewed actions only. A read-only inspection is not a mutation capability.
def validate(task):
    if not isinstance(task,dict) or set(task)!={"goals"}:raise ValueError("Invalid goal task")
    goals=task["goals"]
    if not isinstance(goals,list) or not gw.count_ok(len(goals),"MAX_GOALS"):raise ValueError("Goal budget")
    for g in goals:
        if not isinstance(g,dict):raise ValueError("Invalid goal")
        kind=g.get("kind")
        if kind=="tab":
            if set(g)!={"kind","package","target"}:raise ValueError("Invalid tab goal")
            pkg=gw.literal(g["package"],"package");t=gw.literal(g["target"],"ui_label")
            if not nav.target_admitted(pkg,t):raise ValueError("Unreviewed tab goal")
        elif kind=="local_search_trial":
            if set(g)!={"kind","app","name","sha256"}:raise ValueError("Invalid search goal")
            for key,t in [("app","local_search_app"),("name","filename"),("sha256","sha256")]:gw.literal(g[key],t)
        elif kind=="find_label":
            if set(g)!={"kind","package","label","direction"}:raise ValueError("Invalid find goal")
            for key,t in [("package","package"),("label","ui_label"),("direction","scroll_direction")]:gw.literal(g[key],t)
        elif kind=="inspect":
            if set(g)!={"kind","package"}:raise ValueError("Invalid inspection goal")
            gw.literal(g["package"],"package")
        else:raise ValueError("Unreviewed goal kind")
    return task
digest=ar.digest
def create(task,folder=None):
    validate(task)
    folder=BASE/"agent-runs" if folder is None else Path(folder)
    folder.mkdir(mode=0o700,exist_ok=True)
    d={"id":uuid.uuid4().hex,"version":VERSION,"digest":digest(task),"state":"READY","next":0,"total":len(task["goals"]),"receipts":[]}
    return ar.create_checkpoint(folder,d)
def step(i,op,**args):return {"id":i,"op":op,"args":args}
def ref(i,field):return {"from":i,"field":field}
def load(id):return ar.load_checkpoint(BASE/"agent-runs",id)
def check(d,task):
    validate(task)
    n=d.get("next");rows=d.get("receipts")
    if d.get("version")!=VERSION or d.get("digest")!=digest(task) or d.get("total")!=len(task["goals"]):raise RuntimeError("Task identity mismatch")
    if type(n) is not int or not 0<=n<=d["total"] or not isinstance(rows,list) or len(rows)!=n:raise RuntimeError("Invalid task progress")
    if any(row.get("index")!=i or row.get("verified") is not True or row.get("kind")!=task["goals"][i]["kind"] for i,row in enumerate(rows)):raise RuntimeError("Invalid milestone receipt")
    if d.get("state") not in {"READY","PAUSED","DONE","BLOCKED","IN_FLIGHT"}:raise RuntimeError("Invalid task state")
    if d["state"]=="DONE" and n!=d["total"]:raise RuntimeError("Incomplete DONE")
    if d["state"] in {"READY","DONE"} and "active" in d:raise RuntimeError("Unexpected active milestone")
    if "active" in d or d["state"]=="IN_FLIGHT":
        a=d.get("active")
        if not isinstance(a,dict) or a.get("index")!=n or n>=len(task["goals"]):raise RuntimeError("Active milestone mismatch")
        children=a.get("children")
        if not isinstance(children,list) or len(set(children))!=len(children) or len(children)>(2 if task["goals"][n]["kind"]=="tab" else 1):
            raise RuntimeError("Invalid child references")
def plan_for(g,observation):
    kind=g["kind"]
    if kind=="find_label":
        return "semantic_exploration",[step("goal","explore_label",package=g["package"],label=g["label"],direction=g["direction"])]
    if kind=="inspect":return "inspect",[step("inspect","inspect_app",package=g["package"])]
    if kind=="tab":
        if observation.get("matched") is True:
            return "already_satisfied",[step("goal","check_navigation_target",package=g["package"],target=g["target"])]
        return "navigate",[step("go","navigate_tab_auto",package=g["package"],target=g["target"]),step("goal","check_navigation_target",package=g["package"],target=g["target"])]
    pkg,vid=gw.local_search_identity(g["app"]);data=ref("read","text")
    def edit(i,expected,text):return step(i,"edit_focused_text",package=pkg,view_id=vid,expected=expected,text=text,span="all")
    # Read/hash first; prepare only after integrity check. Ephemeral source never saved.
    return "verified_transfer",[step("find","find_file",name=g["name"]),step("read","read_text_file",name=ref("find","name")),step("hash","verify_file",name=ref("find","name"),sha256=g["sha256"]),step("prepare","prepare_local_search",app=g["app"]),edit("fill","",data),step("filled","check_local_search",app=g["app"],expected=data),edit("clear",data,""),step("goal","check_local_search",app=g["app"],expected="")]
def advance(c,task,d,path,*,limit=None,budget=None,dispatch=None,gate=None,child_factory=ur.create_checkpoint):
    check(d,task)
    if json.loads(Path(path).read_text())!=d:raise RuntimeError("Stale checkpoint; no replay")
    if d["state"]=="BLOCKED":raise RuntimeError("Review required; no replay")
    if d["state"]=="DONE":return d
    import math
    if limit is None:limit=gw.owner_count("MAX_GOALS",len(task["goals"]))
    if budget is None:budget=gw.owner_time()
    if type(limit) is not int or limit<1 or isinstance(budget,bool) or not isinstance(budget,(int,float)) or not math.isfinite(budget) or budget<=0:raise ValueError("Execution budget")
    start=time.monotonic();done=0
    def stop(reason,state="BLOCKED"):
        d["state"]=state;d["reason"]=reason;ar.atomic(path,d);return d
    def child(plan,slot=0):
        children=d["active"]["children"]
        if slot<len(children):
            p,cp=ur.load_checkpoint(children[slot])
            ur.check(p,plan)
            if p.get("source")!="goal" or p.get("parent")!=d["id"]:
                raise RuntimeError("Child identity mismatch")
        else:
            p,cp=child_factory(plan)
            p.update(source="goal",parent=d["id"]);ar.atomic(cp,p)
            children.append(p["id"]);ar.atomic(path,d)
        remaining=budget-(time.monotonic()-start)
        if p["state"]=="DONE" or remaining<=0:return p
        kw={"budget":remaining}
        def bound_dispatch(conn,op,args):
            out=(dispatch or gw.dispatch)(conn,op,args)
            if kind=="local_search_trial" and op=="read_text_file":
                # Bind the actual in-memory payload to the expected file hash.
                # Reject normalized/truncated or changed data before opening an editor.
                if hashlib.sha256(out["text"].encode("utf-8")).hexdigest()!=g["sha256"]:raise RuntimeError("Payload integrity mismatch")
                gw.literal(out["text"],"editor_text")
            return out
        kw["dispatch"]=bound_dispatch
        if gate is not None:kw["gate"]=gate
        return ur.advance(c,plan,p,cp,**kw)[0]
    def unfinished(cp,reason):
        if cp["state"] in {"READY","PAUSED"}:return stop(cp.get("reason",reason),"PAUSED")
        return stop(reason)
    while d["next"]<d["total"] and done<limit:
        if time.monotonic()-start>=budget:return stop("BOUNDARY_BUDGET","PAUSED")
        i=d["next"];g=task["goals"][i];kind=g["kind"]
        if "active" not in d:
            # Changing UI availability is a reason to refresh before dispatch.
            try:
                if not (gate or ur.guard)(c,"interaction_status"):return stop("CAPTURE_ACTIVE","PAUSED")
                status=(dispatch or gw.dispatch)(c,"interaction_status",{})
                if not ur.result_verified("interaction_status",status):return stop("READINESS_UNVERIFIED","PAUSED")
                if not status["available"]:return stop("INTERACTION_UNAVAILABLE","PAUSED")
            except Exception:return stop("READINESS_UNVERIFIED","PAUSED")
            d["active"]={"index":i,"children":[]}
        d.pop("reason",None);d["state"]="IN_FLIGHT";ar.atomic(path,d)
        try:
            observation={}
            if kind=="tab":
                probe=[step("probe","check_navigation_target",package=g["package"],target=g["target"])]
                cp=child(probe)
                if cp["state"]!="DONE":return unfinished(cp,"PROBE_UNVERIFIED")
                observation=cp["results"][0]
                if type(observation.get("matched")) is not bool:return stop("PROBE_UNVERIFIED")
            strategy,plan=plan_for(g,observation);ur.validate(plan)
            cp=child(plan,int(kind=="tab"))
            if cp["state"]!="DONE":return unfinished(cp,"MILESTONE_UNVERIFIED")
            # Durable evidence includes earlier steps across process boundaries.
            out={row["id"]:row for row in cp["results"]}
            verified=(out.get("inspect",{}).get("geometry_verified") is True if kind=="inspect" else out.get("goal",{}).get("matched") is True)
            if kind=="local_search_trial":
                verified=verified and out.get("filled",{}).get("matched") is True and out.get("hash",{}).get("matched") is True and all(out[step].get("submitted") is False for step in ("prepare","fill","clear"))
            if not verified:return stop("GOAL_NOT_MET")
        except Exception:return stop("OUTCOME_REVIEW_REQUIRED")
        row={"index":i,"kind":kind,"strategy":strategy,"verified":True,"children":d["active"]["children"],"steps":cp["next"]+(1 if kind=="tab" else 0)}
        d["receipts"].append(row);d["next"]+=1;done+=1;d.pop("active");d["state"]="READY";ar.atomic(path,d)
        print(json.dumps(row),flush=True)
    d["state"]="DONE" if d["next"]==d["total"] else "PAUSED"
    if d["state"]=="PAUSED":d["reason"]="MILESTONE_BOUNDARY"
    ar.atomic(path,d);return d
