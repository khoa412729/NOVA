"""Read-only observation and bounded synthetic-file acceptance, no clipboard overwrite."""
import json,sys,time,fcntl,hashlib,uuid,os,stat
from pathlib import Path
import ui_agent as u,universal_runtime as rt,workflow as w,multimodal_runtime as mm,native_vision as nv,local_vision as lv,agent_gateway as gw,execution_engine as ex
BASE=u.BASE
def visible_text(f,selector):
    if f.get("truncated") or f.get("sensitive_fields_omitted"):raise RuntimeError("Incomplete or sensitive window")
    hits=[n for n in f["nodes"] if selector(n)]
    if len(hits)!=1:raise RuntimeError("Text target absent or ambiguous")
    t=hits[0].get("text")
    cap=gw.owner_count("MAX_VISIBLE_TEXT_CHARS")
    if not isinstance(t,str) or not t.strip() or (cap is not None and len(t)>cap):raise RuntimeError("No verified visible text or owner budget exceeded")
    return t
def bounded_bytes(p,limit):
    # Read only the exact regular file; verify identity and metadata before returning.
    identity=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns,s.st_ctime_ns)
    def read_once():
        fd=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        with os.fdopen(fd,"rb") as fp:
            st=os.fstat(fp.fileno())
            if not stat.S_ISREG(st.st_mode) or (limit is not None and st.st_size>limit):raise RuntimeError("Unsupported file or owner size budget")
            raw=fp.read(st.st_size+1)
            end=os.fstat(fp.fileno())
            if len(raw)!=st.st_size or identity(end)!=identity(os.lstat(p)):raise RuntimeError("File changed during read")
            return raw,identity(st),identity(end)
    raw,before,after=read_once()
    if before==after:return raw
    # Some Android shared-storage reads can coincide with a ctime-only update.
    # Require a new authorized open, the same file, a stable second read, and exact content.
    if before[:-1]!=after[:-1]:raise RuntimeError("File changed during read")
    second,second_before,second_after=read_once()
    if second_before!=after or second_after!=after or raw!=second:raise RuntimeError("File changed during verification read")
    return second
def image_read(p,lang="eng"):
    byte_budget=gw.owner_count("MAX_LOCAL_IMAGE_BYTES",32*1024*1024)
    pixel_budget=gw.owner_count("MAX_LOCAL_IMAGE_PIXELS",32000000)
    raw=bounded_bytes(p,byte_budget)
    width,height=lv.image_dimensions(raw)
    if width*height>pixel_budget:raise RuntimeError("Owner local image pixel budget exceeded")
    return {"width":width,"height":height,"words":nv.ocr(raw,lang,max_bytes=byte_budget,timeout=gw.owner_duration("LOCAL_OCR_SECONDS",30))["words"]}
def text_read(p):
    if p.suffix.lower() not in {".txt",".md",".csv",".json",".log"}:raise RuntimeError("Unsupported text format")
    try:t=bounded_bytes(p,gw.owner_count("MAX_TEXT_BYTES")).decode("utf-8-sig")
    except UnicodeError:raise RuntimeError("Not UTF-8 text")
    cap=gw.owner_count("MAX_TEXT_CHARS")
    if "\x00" in t or (cap is not None and len(t)>cap):raise RuntimeError("Invalid text or owner output budget exceeded")
    return t
def copy_fixture(src,dst):
    # Both paths must be the synthetic test directory, never overwrite existing files.
    if src.parent!=dst.parent or not src.parent.name.startswith("POCO-QA-") or src.is_symlink():raise RuntimeError("Unsafe fixture path")
    if src.stat().st_size>1400000:raise RuntimeError("File too large")
    raw=src.read_bytes()
    with dst.open("xb") as f:f.write(raw);f.flush();os.fsync(f.fileno())
    return hashlib.sha256(raw).digest()==hashlib.sha256(dst.read_bytes()).digest()
def selftest():
    f={"nodes":[{"text":"sample","id":"n1"}]}
    assert visible_text(f,lambda n:n["id"]=="n1")=="sample"
    for q in ({"nodes":[]},{"nodes":f["nodes"]*2},{**f,"truncated":True},{**f,"sensitive_fields_omitted":True}):
        try:visible_text(q,lambda n:n["id"]=="n1");assert False
        except RuntimeError:pass
    print(json.dumps({"status":"PASS","checks":5,"mock":True}))
def suite():
    rows=[]
    def test(name,fn):
        t=time.monotonic()
        try:
            d=fn()
            row={"test":name,"status":"PASS",**d}
        except Exception as e:row={"test":name,"status":"UNVERIFIED","reason":str(e)[:140]}
        row["ms"]=round((time.monotonic()-t)*1000);rows.append(row);print(json.dumps(row),flush=True)
        return row["status"]=="PASS"
    with open(BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input")
        with rt.Session() as s:
            if s.call("core").get("version")!="2.2.0-local" or not s.call("ping").get("pong"):raise RuntimeError("Core mismatch")
            w.call("open-fixture");time.sleep(.8)
            a=u.Agent(mm.FIXTURE,s.call)
            folder=Path("/sdcard/Download")/("POCO-QA-"+uuid.uuid4().hex)
            folder.mkdir()
            src=folder/"fixture.jpg";dst=folder/"copy.jpg";txt=folder/"visible.txt"
            try:
                def capture():
                    f,_,raw=mm.frame(a,s.call)
                    with src.open("xb") as fp:fp.write(raw)
                    return {"synthetic_image":True,"bytes":len(raw)}
                def read_image():
                    o=image_read(src)
                    if o["width"]!=1268 or o["height"]!=2756 or not any(x["text"]=="POCO_TEST_INPUT" for x in o["words"]):raise RuntimeError("Image readback unverified")
                    return {"width":o["width"],"height":o["height"],"ocr_verified":True,"words":len(o["words"])}
                def text():
                    f=mm.settled_fixture(a)
                    val=visible_text(f,lambda n:n.get("text")=="POCO TEST LAB")
                    with txt.open("x") as fp:fp.write(val)
                    if txt.read_text()!="POCO TEST LAB":raise RuntimeError("Text transfer unverified")
                    return {"text_verified":True,"android_clipboard_unchanged":True}
                if test("capture_fixture_image",capture):
                    test("read_image_ocr",read_image)
                    def copy():
                        if not copy_fixture(src,dst):raise RuntimeError("Copied content mismatch")
                        return {"hash_verified":True,"synthetic_file_only":True}
                    test("copy_image_file",copy)
                test("extract_visible_text",text)
                apps=s.call("apps")["apps"]
                candidate=next((p for p in ("com.android.deskclock","com.miui.compass") if sum(x.get("package")==p for x in apps)==1),None)
                def inspect():
                    if candidate is None:raise RuntimeError("No approved new-app candidate installed")
                    d=gw.inspect(s.call,candidate)
                    return {"package":candidate,"node_count":d["node_count"],"geometry_verified":d["geometry_verified"],"navigation_only":True}
                test("inspect_unlearned_app",inspect)
            finally:
                for p in (src,dst,txt):p.unlink(missing_ok=True)
                folder.rmdir()
            test("fixture_cleanup",lambda:{"verified":True} if not folder.exists() else (_ for _ in ()).throw(RuntimeError("Cleanup failed")))
    rt.receipt(rows)
    print(json.dumps({"passed":sum(r["status"]=="PASS" for r in rows),"expected":6,"clipboard_changed":False}),flush=True)
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest()
    elif sys.argv[1:]==["--suite"]:suite()
    else:sys.exit("Use --selftest or --suite")
