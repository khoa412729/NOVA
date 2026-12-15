#!/data/data/com.termux/files/usr/bin/python
"""Finite observed-state navigation recipes. No destructive or external actions."""
import ui_agent as u, json, time, sys, fcntl
from pathlib import Path
BASE=u.BASE
def has(f,labels):
    visible={n.get("text","") for n in f.get("nodes",[])}
    return all(x in visible for x in labels)
def target_node(f,label):
    nodes=f.get("nodes",[])
    hits=[n for n in nodes if n.get("text")==label and n.get("enabled",True)]
    if len(hits)!=1:raise RuntimeError("Target absent or ambiguous")
    n=hits[0]
    if n.get("clickable"):return n["id"]
    b=n["bounds"]
    candidates=[q for q in nodes if q.get("clickable") and q.get("enabled",True) and q["bounds"][0]<=b[0] and q["bounds"][1]<=b[1] and q["bounds"][2]>=b[2] and q["bounds"][3]>=b[3]]
    if len(candidates)!=1:raise RuntimeError("Container absent or ambiguous")
    return candidates[0]["id"]
def run(r,a,sleep=time.sleep):
    if r["package"]!=a.pkg or r["effect"]!="navigate" or r["max_actions"]!=1:raise ValueError("Unsupported recipe")
    a.open()
    f=a.observe(True)
    if has(f,r["goal_markers"]):return {"status":"ALREADY_DONE","actions":0}
    if not has(f,r["start_markers"]):return {"status":"UNKNOWN_STATE","actions":0}
    node=target_node(f,r["target"])
    a.act("click",node)
    for _ in range(6):
        f=a.observe(True)
        if has(f,r["goal_markers"]):return {"status":"PASS","actions":1}
        sleep(.25)
    return {"status":"UNVERIFIED","actions":1,"retry":False}
def selftest():
    r={"package":"test.app","effect":"navigate","max_actions":1,"start_markers":["Start"],"goal_markers":["Done"],"target":"Start"}
    class Fake:
        pkg="test.app"
        def __init__(self,mode):self.mode=mode;self.actions=0
        def open(self):pass
        def observe(self,_):
            labels=["Done"] if self.mode=="done" or self.actions else ["Start"] if self.mode=="start" else ["Unknown"]
            return {"nodes":[{"id":"n1","text":x,"clickable":True} for x in labels]}
        def act(self,*args):self.actions+=1
    for mode,status,count in [("done","ALREADY_DONE",0),("start","PASS",1),("unknown","UNKNOWN_STATE",0)]:
        a=Fake(mode);assert run(r,a,lambda _:None)=={"status":status,"actions":count}
    try:target_node({"nodes":[]},"x");assert False
    except RuntimeError:pass
    print(json.dumps({"status":"PASS","checks":4,"mock":True}))
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest();sys.exit(0)
    if sys.argv[1:]!=["settings-about"]:sys.exit("Use settings-about or --selftest")
    r=json.loads((BASE/"recipes/settings-about.json").read_text())
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        a=u.Agent(r["package"]);t=time.monotonic();out=run(r,a)
        out["ms"]=round((time.monotonic()-t)*1000);print(json.dumps(out))
