"""Bounded goal planning and verified reversible tab exploration; no arbitrary UI actions."""
import sys,json,time,fcntl,unicodedata,re,uuid,os
import ui_agent as u,universal_runtime as rt,adaptive_runtime as ad,execution_engine as ex,autonomous_runtime as ar
BASE=u.BASE
TABS={
 "gallery":("com.miui.gallery",{"photos":"Ảnh","collections":"Bộ sưu tập"}),
 "calculator":("com.miui.calculator",{"standard":"Máy tính","conversion":"Chuyển đổi"})
}
ALIASES={
 "mở ảnh":"gallery.photos","mở bộ sưu tập":"gallery.collections",
 "mở máy tính":"calculator.standard","mở chuyển đổi đơn vị":"calculator.conversion",
 "mở giới thiệu điện thoại":"settings.about","mở wifi":"settings.wifi",
 "mở bluetooth":"settings.bluetooth","mở cài đặt":"settings.home",
 "kiểm thử bản nháp messenger":"messenger.draft_qa","kiểm thử tìm tệp":"files.find_fixture",
 "kiểm thử nhập chrome":"input.chrome","kiểm thử nhập google files":"input.google_files",
 "kiểm thử nhập xiaomi files":"input.xiaomi_files","kiểm thử nhập file manager+":"input.filemanager_plus",
}
GOALS={**ar.GOALS,**{f"{group}.{state}":None for group,(_,tabs) in TABS.items() for state in tabs}}
def norm(s):return " ".join(unicodedata.normalize("NFC",s).casefold().split())
def within_owner_count(n,name):
    raw=os.environ.get("POCO_"+name)
    return n>=1 and (raw is None or (int(raw)>0 and n<=int(raw)))
def plan(text):
    if not isinstance(text,str) or not within_owner_count(len(text),"MAX_GOAL_CHARS"):raise ValueError("Invalid request")
    parts=re.split(r"\s*(?:;|\brồi\b|\bsau đó\b)\s*",norm(text))
    if not within_owner_count(len(parts),"MAX_GOALS"):raise ValueError("Plan exceeds budget")
    # All clauses must be recognized before any action.
    if any(p not in ALIASES for p in parts):raise ValueError("Unsupported or ambiguous goal; no execution")
    return [ALIASES[p] for p in parts]
def tab_target(group,label,n):
    if group=="gallery":return n.get("description")==label and n.get("clickable") and not n.get("view_id")
    return n.get("text")==label and not n.get("view_id")
def state_of(group,f):
    pkg,tabs=TABS[group]
    if f.get("package")!=pkg or f.get("sensitive_fields_omitted") or f.get("truncated"):return None
    selected=[]
    for state,label in tabs.items():
        hits=[n for n in f["nodes"] if tab_target(group,label,n)]
        if len(hits)!=1:return None
        if hits[0].get("selected"):selected.append(state)
    if len(selected)!=1:return None
    state=selected[0];labels={n.get("text") for n in f["nodes"]}
    if group=="gallery" and state=="collections" and not {"Album","Camera","Tất cả ảnh"}<=labels:return None
    if group=="calculator" and state=="conversion" and not {"Độ dài","Diện tích","Thời gian"}<=labels:return None
    if group=="calculator" and state=="standard" and not {"0","1","2"}<=labels:return None
    return state
def move(a,group,goal):
    f=ad.stable(a);source=state_of(group,f)
    if source is None:raise RuntimeError("Unknown screen; no navigation")
    if source==goal:return {"status":"ALREADY_DONE","from":source,"to":goal,"actions":0}
    label=TABS[group][1][goal]
    # Only public tab controls. Never select an album item, file, conversion value or ad.
    ex.navigate_control(a,lambda n:tab_target(group,label,n))
    for _ in range(8):
        time.sleep(.2);f=a.observe(True)
        if state_of(group,f)==goal:return {"status":"PASS","from":source,"to":goal,"actions":1}
    raise RuntimeError("Tab destination not verified")
def learn_roundtrip(c,group):
    pkg,tabs=TABS[group];a=rt.open_app(pkg,c)
    source=state_of(group,ad.stable(a))
    if source is None:raise RuntimeError("Unknown initial tab")
    other=next(s for s in tabs if s!=source)
    x=move(a,group,other);y=move(a,group,source)
    if x["status"]!="PASS" or y["status"]!="PASS":raise RuntimeError("Both directions required")
    p=BASE/"learned-tab-routes.json"
    db=json.loads(p.read_text()) if p.exists() else {"version":1,"groups":{}}
    record=db["groups"].setdefault(group,{"package":pkg,"edges":{}})
    if record["package"]!=pkg:raise RuntimeError("Route package mismatch")
    for row in (x,y):
        key=row["from"]+"->"+row["to"]
        entry=record["edges"].setdefault(key,{"verified_count":0})
        entry["verified_count"]+=1
        entry["last_verified"]=int(time.time())
    ar.atomic(p,db)
    return {"status":"PASS","group":group,"verified_edges":2,"restored":True}
def tab_goal(c,goal):
    group,state=goal.split(".",1);pkg,_=TABS[group]
    db=json.loads((BASE/"learned-tab-routes.json").read_text())
    record=db["groups"].get(group,{})
    if record.get("package")!=pkg:raise RuntimeError("Route not learned")
    a=rt.open_app(pkg,c);current=state_of(group,ad.stable(a))
    if current is None:raise RuntimeError("Unknown screen")
    if current!=state and record.get("edges",{}).get(current+"->"+state,{}).get("verified_count",0)<1:raise RuntimeError("Unverified route")
    return move(a,group,state)
def execute(c,goals):
    if not within_owner_count(len(goals),"MAX_GOALS") or any(g not in GOALS for g in goals):raise ValueError("Invalid plan")
    p=BASE/"goal-plan-checkpoint.json"
    if p.exists() and json.loads(p.read_text())["state"]!="DONE":raise RuntimeError("Prior goal plan unresolved")
    d={"id":uuid.uuid4().hex,"plan":goals,"results":[],"state":"READY"}
    ar.atomic(p,d)
    for g in goals:
        if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input")
        d["state"]="IN_FLIGHT";d["active"]=g;ar.atomic(p,d)
        try:
            row=tab_goal(c,g) if g.split(".")[0] in TABS else ar.run_goal(c,g)
            result={"goal":g,"status":row["status"]}
        except Exception as e:result={"goal":g,"status":"UNVERIFIED","reason":str(e)[:140]}
        if result["status"] not in {"PASS","ALREADY_DONE"}:
            d["state"]="BLOCKED";d["failure"]=result;ar.atomic(p,d);return d
        d["results"].append(result);d.pop("active",None);d["state"]="READY";ar.atomic(p,d)
    d["state"]="DONE";ar.atomic(p,d);return d
def selftest():
    assert plan("Mở ảnh; rồi mở bộ sưu tập".replace("; rồi"," rồi"))==["gallery.photos","gallery.collections"]
    assert plan("Mở máy tính sau đó mở chuyển đổi đơn vị")==["calculator.standard","calculator.conversion"]
    for t in ("xóa tệp","mở ảnh; gửi tin","mở ảnh;"):
        try:plan(t);assert False
        except ValueError:pass
    if os.environ.get("POCO_MAX_GOALS") is None:
        assert len(plan("; ".join(["mở ảnh"]*13)))==13
    def f(selected):
        return {"package":"com.miui.gallery","nodes":[{"description":"Ảnh","clickable":True,"selected":"photos" in selected},{"description":"Bộ sưu tập","clickable":True,"selected":"collections" in selected}]}
    assert state_of("gallery",f(["photos"]))=="photos"
    assert state_of("gallery",f(["photos","collections"])) is None
    assert state_of("gallery",f(["collections"])) is None
    assert state_of("gallery",{**f(["photos"]),"package":"other.app"}) is None
    print(json.dumps({"status":"PASS","checks":10,"mock":True}))
def suite():
    rows=[]
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with rt.Session() as s:
            if s.call("core").get("version")!="2.2.0-local" or not s.call("ping").get("pong"):raise RuntimeError("Core mismatch")
            for group in TABS:
                t=time.monotonic()
                try:row=learn_roundtrip(s.call,group)
                except Exception as e:row={"status":"UNVERIFIED","reason":str(e)[:140],"group":group}
                row["ms"]=round((time.monotonic()-t)*1000);rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
            if all(r["status"]=="PASS" for r in rows):
                goals=plan("mở ảnh; mở bộ sưu tập; mở chuyển đổi đơn vị; mở máy tính")
                d=execute(s.call,goals)
                for row in d["results"]:
                    rows.append(row);print(json.dumps(row),flush=True)
                if d["state"]!="DONE":print(json.dumps({"blocked":d.get("failure")}),flush=True)
    rt.receipt(rows)
    print(json.dumps({"passed":sum(r["status"] in {"PASS","ALREADY_DONE"} for r in rows),"expected":6,"learned_roundtrips":2,"scope":"reviewed tabs only"}),flush=True)
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest()
    elif sys.argv[1:]==["--suite"]:suite()
    elif len(sys.argv)==3 and sys.argv[1]=="--plan":print(json.dumps(plan(sys.argv[2]),ensure_ascii=False))
    elif len(sys.argv)==3 and sys.argv[1]=="--execute":
        goals=plan(sys.argv[2])
        with open(BASE/"workflow.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            with rt.Session() as s:
                if s.call("core").get("version")!="2.2.0-local" or not s.call("ping").get("pong"):raise RuntimeError("Core mismatch")
                print(json.dumps(execute(s.call,goals),ensure_ascii=False))
    else:sys.exit("Use --selftest, --suite, --plan TEXT or --execute TEXT")
