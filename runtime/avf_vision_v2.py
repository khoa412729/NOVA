"""Termux-side image-only bridge. No remote shell, no retries of uncertain requests."""
import pathlib,json,uuid,hashlib,os,base64,time,re,fcntl,sys
import ui_agent as u,vision_agent as v,universal_runtime as rt
ROOT=pathlib.Path("/sdcard/Download/poco-avf-vision-v2")
JOBS=ROOT/"jobs"
PRIVATE=u.BASE/"vision-v2-receipts"
PRIVATE.mkdir(mode=0o700,exist_ok=True)
def atomic(p,b):
    tmp=p.with_suffix(p.suffix+".tmp");tmp.write_bytes(b);os.replace(tmp,p)
def submit(op,images,lang="eng+vie",roi=None):
    if op not in {"ocr","compare","match"} or len(images)!=(1 if op=="ocr" else 2):raise ValueError("Operation")
    for b in images:
        if not 0<len(b)<=1400000 or not (b.startswith(b"\xff\xd8") or b.startswith(b"\x89PNG\r\n\x1a\n")):raise ValueError("JPEG or PNG required")
    uid=uuid.uuid4().hex
    for suffix,b in zip(("a","b"),images):atomic(JOBS/(uid+"."+suffix+".jpg"),b)
    q={"id":uid,"operation":op,"sha256":[hashlib.sha256(b).hexdigest() for b in images],"language":lang,"roi":roi}
    atomic(JOBS/(uid+".json"),json.dumps(q).encode())
    return uid
def status(uid):
    if not re.fullmatch(r"[a-f0-9]{32}",uid):raise ValueError("ID")
    p=JOBS/(uid+".result.json")
    if not p.exists():return {"id":uid,"status":"UNCERTAIN" if (JOBS/(uid+".claim")).exists() else "QUEUED"}
    if p.stat().st_size>100000:raise ValueError("Receipt size")
    d=json.loads(p.read_text())
    if d.get("id")!=uid or d.get("protocol")!=2:raise ValueError("Receipt mismatch")
    atomic(PRIVATE/(uid+".json"),json.dumps(d,ensure_ascii=False).encode())
    return d
def fuse(frame,receipt):
    """Report OCR overlap with accessible labels; do not infer permission or click."""
    if receipt.get("status")!="PASS" or receipt.get("operation")!="ocr":raise ValueError("OCR result")
    if type(receipt.get("width"))!=int or type(receipt.get("height"))!=int:raise ValueError("Geometry")
    labels={str(n.get(k,"")).strip().casefold() for n in frame.get("nodes",[]) for k in ("text","description") if str(n.get(k,"")).strip()}
    hits=[word for word in receipt.get("words",[]) if str(word.get("text","")).strip().casefold() in labels]
    return {"ocr_words":len(receipt.get("words",[])),"exact_accessibility_matches":len(hits),"actions":0}
def prepare():
    # New image pair from the controlled test app; no personal screenshots in shared storage.
    import workflow
    workflow.call("open-fixture");time.sleep(.6)
    with rt.Session() as s:
        a=u.Agent("com.mobilemcp.pro",s.call)
        f=a.observe(True)
        if not any(n.get("text")=="POCO TEST LAB" for n in f["nodes"]):raise RuntimeError("Fixture absent")
        f,d,before=v.capture(a.pkg,s.call)
        f=a.observe(True);a.act("click",a.select("POCO_TEST_BUTTON"))
        time.sleep(.3)
        f,d,after=v.capture(a.pkg,s.call)
        f=a.observe(True)
        if not any(n.get("text")=="POCO_CLICK_OK" for n in f["nodes"]):raise RuntimeError("Action unverified")
        ids={"ocr":submit("ocr",[after]),"compare":submit("compare",[before,after]),"match":submit("match",[before,after],roi=[.30,.201,.70,.222])}
        atomic(PRIVATE/"latest.json",json.dumps({"jobs":ids,"frame":f}).encode())
        print(json.dumps({"new_images":2,"verified_fixture_click":True,"jobs":ids},ensure_ascii=False))
def collect():
    q=json.loads((PRIVATE/"latest.json").read_text());out={k:status(i) for k,i in q["jobs"].items()}
    summary={k:{x:y for x,y in d.items() if x!="words"} for k,d in out.items()}
    if out["ocr"].get("status")=="PASS":
        summary["fusion"]=fuse(q["frame"],out["ocr"])
    print(json.dumps(summary,ensure_ascii=False))
if __name__=="__main__":
    if sys.argv[1:]==["prepare"]:
        with open(u.BASE/"workflow.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB);prepare()
    elif sys.argv[1:]==["collect"]:collect()
    else:sys.exit("prepare | collect")
