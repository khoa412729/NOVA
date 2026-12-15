"""Authenticated DroidPilot native file/API bridge, no public listener."""
import base64, hashlib, json, os, pathlib, sys, tempfile, uuid
import ui_agent as u
CHUNK=32768
def cap(op,**params):
    return u.invoke("capability",{"op":op,**params})
def sha256(path):
    h=hashlib.sha256()
    with open(path,"rb") as f:
        for block in iter(lambda:f.read(65536),b""):h.update(block)
    return h.hexdigest()
def push(source,name=None,transfer_id=None):
    from universal_runtime import Session
    with Session() as session:
        return _push(session.call,source,name,transfer_id)
def _push(call,source,name=None,transfer_id=None):
    def cap(op,**args):return call("capability",{"op":op,**args})
    source=pathlib.Path(source)
    if not source.is_file():raise ValueError("Expected regular file")
    name=name or source.name
    size=source.stat().st_size;digest=sha256(source)
    transfer_id=transfer_id or uuid.uuid4().hex
    b=cap("file_begin",transfer_id=transfer_id,name=name,size=size,sha256=digest)
    offset=b["offset"]
    if not isinstance(offset,int) or not 0<=offset<=size:raise RuntimeError("Invalid remote offset")
    if b.get("state")!="DONE":
        with source.open("rb") as f:
            f.seek(offset)
            while offset<size:
                data=f.read(min(CHUNK,size-offset))
                if not data:raise RuntimeError("Source changed")
                r=cap("file_chunk",transfer_id=transfer_id,offset=offset,data_b64=base64.b64encode(data).decode())
                if r.get("accepted") is not True or r.get("offset")!=offset+len(data):raise RuntimeError("Chunk acknowledgement mismatch")
                offset=r["offset"]
        if sha256(source)!=digest:raise RuntimeError("Source changed before completion")
        cap("file_finish",transfer_id=transfer_id)
    i=cap("file_info",name=name)
    if i!={"name":name,"size":size,"sha256":digest}:raise RuntimeError("Remote readback mismatch")
    return {"status":"PASS","transfer_id":transfer_id,"file":i}
def pull(name,destination):
    from universal_runtime import Session
    with Session() as session:
        return _pull(session.call,name,destination)
def _pull(call,name,destination):
    def cap(op,**args):return call("capability",{"op":op,**args})
    target=pathlib.Path(destination)
    if target.exists():raise FileExistsError(target)
    i=cap("file_info",name=name)
    size=i["size"];offset=0;h=hashlib.sha256()
    fd,temp=tempfile.mkstemp(prefix=".droidpilot-",dir=target.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            while offset<size:
                r=cap("file_read",name=name,offset=offset,length=min(CHUNK,size-offset))
                b=base64.b64decode(r["data_b64"],validate=True)
                if r["offset"]!=offset or not b or r["length"]!=len(b) or r["next"]!=offset+len(b):raise RuntimeError("Chunk mismatch")
                f.write(b);h.update(b);offset+=len(b)
            f.flush();os.fsync(f.fileno())
        if offset!=size or h.hexdigest()!=i["sha256"] or cap("file_info",name=name)!=i:raise RuntimeError("File integrity mismatch")
        # Android Python does not expose link(), and shared storage may not
        # support hardlinks. Publish verified bytes using exclusive creation.
        import shutil
        with open(temp,"rb") as src, target.open("xb") as dst:
            shutil.copyfileobj(src,dst,65536);dst.flush();os.fsync(dst.fileno())
        if target.stat().st_size!=size or sha256(target)!=i["sha256"]:raise RuntimeError("Local publication verification failed; inspect destination")
        return {"status":"PASS","path":str(target),"file":i}
    finally:os.unlink(temp)
def ocr(name,lang="eng+vie"):
    import native_vision
    with tempfile.TemporaryDirectory() as td:
        p=pathlib.Path(td)/"image"
        pull(name,p)
        return native_vision.ocr(p.read_bytes(),lang,include_line=True,max_bytes=p.stat().st_size)
def main():
    a=sys.argv[1:]
    if len(a)==1 and a[0].startswith("{"):
        p=json.loads(a[0]);op=p.pop("op");r=cap(op,**p)
    elif a and a[0]=="push" and len(a) in (2,3,4):r=push(*a[1:])
    elif a and a[0]=="pull" and len(a)==3:r=pull(*a[1:])
    elif a and a[0]=="ocr" and len(a) in (2,3):r=ocr(*a[1:])
    else:raise ValueError("Use JSON capability, push SOURCE [NAME [TRANSFER_ID]], pull NAME DEST, ocr NAME [LANG]")
    print(json.dumps(r,ensure_ascii=False))
if __name__=="__main__":main()

