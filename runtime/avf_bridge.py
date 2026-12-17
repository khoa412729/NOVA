"""Fixture-only shared-file vision bridge; no open ports or arbitrary execution."""
import json,pathlib,hashlib,uuid,os,sys
BASE=pathlib.Path("/sdcard/Download/poco-avf-vision-v1")
JOBS=BASE/"jobs"
def submit():
    uid=uuid.uuid4().hex
    data={"id":uid,"operation":"fixture_vision","sha256":[hashlib.sha256((BASE/f).read_bytes()).hexdigest() for f in ("fixture-before.jpg","fixture-after.jpg")]}
    tmp=JOBS/(uid+".tmp");tmp.write_text(json.dumps(data));os.replace(tmp,JOBS/(uid+".json"))
    return uid
def status(uid):
    import re
    if not re.fullmatch(r"[a-f0-9]{32}",uid):raise ValueError("Invalid ID")
    p=JOBS/(uid+".result.json")
    if p.exists():
        d=json.loads(p.read_text())
        if d.get("id")!=uid:raise ValueError("Invalid receipt")
        return d
    return {"id":uid,"status":"UNCERTAIN" if (JOBS/(uid+".claim")).exists() else "QUEUED"}
if __name__=="__main__":
    if sys.argv[1:]==["submit"]:print(json.dumps({"id":submit(),"status":"QUEUED"}))
    elif len(sys.argv)==3 and sys.argv[1]=="status":print(json.dumps(status(sys.argv[2])))
    else:sys.exit("submit | status ID")
