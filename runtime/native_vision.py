"""Private on-device OCR and bounded visual template matching, independent of AVF."""
import subprocess,os,csv,io,time,json
import local_vision as lv,learned_ui as lu,ui_agent as u
BASE=u.BASE
def ocr(raw,lang="eng",*,include_line=False,max_bytes=1400000,timeout=15):
    if lang not in {"eng","vie","eng+vie"}:raise ValueError("Language")
    if not 0<len(raw)<=max_bytes or not (raw.startswith(b"\xff\xd8") or raw.startswith(b"\x89PNG\r\n\x1a\n")):raise ValueError("Image")
    t=time.monotonic()
    p=subprocess.run(["tesseract","stdin","stdout","--tessdata-dir",str(BASE/"native-tessdata"),"-l",lang,"--psm","11","-c","tessedit_create_tsv=1"],input=raw,capture_output=True,timeout=timeout,env=dict(os.environ,OMP_THREAD_LIMIT="2"))
    if p.returncode:raise RuntimeError("Native OCR failed")
    from agent_gateway import owner_count
    cap=owner_count("MAX_OCR_WORDS")
    words=[]
    reader=csv.DictReader(io.StringIO(p.stdout.decode("utf-8",errors="replace")),delimiter="\t")
    if not {"text","conf","left","top","width","height"}.issubset(reader.fieldnames or []):raise RuntimeError("Invalid OCR schema")
    for row in reader:
        try:
            text=row["text"].strip();c=float(row["conf"]);x,y,w,h=[int(row[k]) for k in ("left","top","width","height")]
        except (ValueError,KeyError,TypeError):continue
        if text and c>=40 and x>=0 and y>=0 and w>0 and h>0:
            word={"text":text,"confidence":round(c,1),"bounds":[x,y,x+w,y+h]}
            if include_line:
                try:
                    word["line"]=[int(row[k]) for k in ("page_num","block_num","par_num","line_num")]
                    word["position"]=int(row["word_num"])
                except (KeyError,ValueError,TypeError):raise RuntimeError("OCR line identity unavailable")
            words.append(word)
        if cap is not None and len(words)>cap:raise RuntimeError("Owner OCR output budget exceeded")
    return {"status":"PASS","operation":"ocr","words":words,"backend":"termux","elapsed_ms":round((time.monotonic()-t)*1000)}
def region_ocr(raw,roi=(0,0,1,1),*,lang="eng",psm=7,scale=1,timeout=12,tsv=False):
    """Read a specific region, without a game or app-specific dependency."""
    if raw.startswith(b"\x89PNG"):
        from surface_display import png_to_jpeg
        raw=png_to_jpeg(raw)
    w,h,pixels=lv.crop_rgb(lv.decode(raw,scale),roi)
    args=["tesseract","stdin","stdout","-l",lang,"--psm",str(psm)]
    if tsv:args.append("tsv")
    proc=subprocess.run(args,input=f"P6\n{w} {h}\n255\n".encode()+pixels,capture_output=True,timeout=timeout,env=dict(os.environ,OMP_THREAD_LIMIT=os.environ.get("OMP_THREAD_LIMIT","2")))
    if proc.returncode:raise RuntimeError("Region OCR unavailable")
    return proc.stdout.decode(errors="replace").strip(),w,h

def region_labels(raw,roi=(0,0,1,1),*,lang="eng",scale=2,timeout=12,anchor="center"):
    """Group OCR words by line; return label and normalized screen position."""
    data,w,h=region_ocr(raw,roi,lang=lang,psm=11,scale=scale,timeout=timeout,tsv=True)
    from collections import defaultdict
    lines=defaultdict(list)
    for c in csv.DictReader(io.StringIO(data),delimiter="\t"):
        if c.get("level")=="5" and c.get("text","").strip():
            lines[tuple(c[k] for k in ("page_num","block_num","par_num","line_num"))].append(c)
    out=[]
    for rows in lines.values():
        l=min(int(x["left"]) for x in rows);r=max(int(x["left"])+int(x["width"]) for x in rows)
        t=min(int(x["top"]) for x in rows);b=max(int(x["top"])+int(x["height"]) for x in rows)
        out.append((" ".join(x["text"] for x in rows),roi[0]+(l+r)/2/w*(roi[2]-roi[0]),roi[1]+(t if anchor=="top" else (t+b)/2)/h*(roi[3]-roi[1])))
    return out

def label_key(text):
    import unicodedata,re
    return re.sub(r"[^a-z0-9]","",unicodedata.normalize("NFKD",str(text).lower()).encode("ascii","ignore").decode())

def locate_region_label(raw,name,roi=(0,0,1,1),*,contains=False,normalizer=label_key,**kwargs):
    key=normalizer(name)
    hits=[(x,y) for t,x,y in region_labels(raw,roi,**kwargs) if (key in normalizer(t) if contains else key==normalizer(t))]
    return hits[0] if len(hits)==1 else None

def locate_cell_label(raw,name,cells,*,normalizer=label_key,**kwargs):
    """Read per-cell text crops; tap the matching cell rather than a broad OCR midpoint."""
    for roi,point in cells:
        if normalizer(region_ocr(raw,roi,**kwargs)[0])==normalizer(name):return point
    return None

def match(reference,raw,roi,width,height):
    t=time.monotonic()
    a=lv.decode(reference);b=lv.decode(raw)
    template=lu.make_template(a,roi)
    result=lu.locate(b,template)
    if result["status"]!="MATCH":return {"match_status":result["status"],"backend":"termux"}
    x,y=result["center_normalized"]
    tw,th=template["box"][2:]
    w,h=b[:2]
    return {"match_status":"MATCH","score":round(1-result["error"]/255,4),"bounds":[round((x-tw/(2*w))*width),round((y-th/(2*h))*height),round((x+tw/(2*w))*width),round((y+th/(2*h))*height)],"backend":"termux","elapsed_ms":round((time.monotonic()-t)*1000)}
def selftest():
    a=(BASE/"vision-fixture.jpg").read_bytes();b=(BASE/"last-ui-window.jpg").read_bytes()
    m=match(a,b,[.30,.201,.70,.222],1268,2756)
    o=ocr(b)
    assert m["match_status"]=="MATCH" and any(w["text"]=="POCO_CLICK_OK" for w in o["words"])
    print(json.dumps({"match":m,"ocr":{"words":len(o["words"]),"verified":True,"ms":o["elapsed_ms"]}}))
if __name__=="__main__":selftest()
