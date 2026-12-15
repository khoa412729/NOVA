"""Verified visual focus recovery. Only known navigation controls; no arbitrary visual taps."""
import json,time,fcntl,sys,uuid
import ui_agent as u,universal_runtime as rt,adaptive_runtime as ad,input_runtime as ir
import vision_agent as v,local_vision as lv,native_vision as nv
def mapping(f,d):
    b=d.get("image_bounds_screen")
    g=f.get("geometry",{})
    if not d.get("coordinate_mapping_verified") or not g.get("window_bounds_verified") or g.get("display_id")!=0 or b!=g.get("window_bounds"):
        raise RuntimeError("Coordinate mapping unverified")
    if not isinstance(b,list) or len(b)!=4 or b[2]-b[0]!=d.get("width") or b[3]-b[1]!=d.get("height"):
        raise RuntimeError("Image geometry mismatch")
    return b
def roi_for(box,screen):
    x,y,r,b=box;l,t,rr,bb=screen
    if not l<=x<r<=rr or not t<=y<b<=bb:raise RuntimeError("Target outside window")
    return ((x-l)/(rr-l),(y-t)/(bb-t),(r-l)/(rr-l),(b-t)/(bb-t))
def candidates(f,selector):
    return [n for n in f["nodes"] if n.get("enabled",True) and selector(n)]
def unique(f,selector):
    m=candidates(f,selector)
    if len(m)!=1:raise RuntimeError("Target absent or ambiguous")
    return m[0]
def capture(a):
    f,d,raw=v.capture(a.pkg,a.call)
    return f,d,lv.decode(raw)
def guarded_tap(a,selector):
    f=ad.stable(a);n=unique(f,selector)
    if f.get("sensitive_fields_omitted"):raise RuntimeError("Sensitive window")
    first,d,img=capture(a);screen=mapping(first,d)
    if first["window"]!=f["window"] or first["geometry"]!=f["geometry"]:raise RuntimeError("Window changed")
    roi=roi_for(n["bounds"],screen)
    time.sleep(.65)
    second,d2,img2=capture(a)
    if second["window"]!=first["window"] or mapping(second,d2)!=screen or second["geometry"]!=first["geometry"]:raise RuntimeError("Window changed")
    stable=lv.compare(img,img2,roi)
    if not stable["stable"]:raise RuntimeError("Target region changed")
    fresh=a.observe(True);target=unique(fresh,selector)
    if fresh["window"]!=first["window"] or fresh["geometry"]!=first["geometry"] or target["bounds"]!=n["bounds"] or fresh.get("sensitive_fields_omitted"):raise RuntimeError("Target changed")
    l,t,r,b=target["bounds"]
    a.act("tap_xy",effect="navigate",x=(l+r)/2,y=(t+b)/2)
    return {"visual_stability":True,"coordinate_mapping":True}
class FocusedEditor(ir.Editor):
    """Match a known focused editor by resource identity; hints may change after typing."""
    def observe(self):
        f=self.a.observe(True)
        if f.get("sensitive_fields_omitted"):raise RuntimeError("Sensitive input window")
        if self.window is not None and f["window"]!=self.window:raise RuntimeError("Editor window changed")
        self.window=f["window"]
        if not self.view_id:raise RuntimeError("Editor resource identity missing")
        hits=[n for n in f["nodes"] if n.get("editable") and n.get("focused") and n.get("enabled",True) and n.get("view_id")==self.view_id]
        if len(hits)!=1:raise RuntimeError("Editor absent or ambiguous")
        return hits[0]
def get_editor(a):
    for _ in range(8):
        time.sleep(.2);f=a.observe(True)
        if f.get("sensitive_fields_omitted"):raise RuntimeError("Sensitive editor")
        hits=[n for n in f["nodes"] if n.get("editable") and n.get("focused") and n.get("enabled",True)]
        if len(hits)==1:
            n=hits[0]
            if n.get("showing_hint") or ir.value(n)=="":
                return FocusedEditor(a,n.get("hint",""),n.get("view_id"))
            raise RuntimeError("Existing text; no overwrite")
        if len(hits)>1:raise RuntimeError("Ambiguous editor")
    raise RuntimeError("Focus not verified")
def test_search(c,pkg,selector):
    a=rt.open_app(pkg,c)
    f=ad.stable(a)
    already=any(n.get("editable") and n.get("focused") for n in f["nodes"])
    metrics={"visual_tap":False,"focus_reused":True} if already else {"visual_tap":True,**guarded_tap(a,selector)}
    editor=get_editor(a)
    expected_ids={"com.mi.android.globalFileexplorer":"android:id/input","com.google.android.apps.nbu.files":"com.google.android.apps.nbu.files:id/search_box","com.android.chrome":"com.android.chrome:id/url_bar"}
    if editor.view_id!=expected_ids.get(pkg):raise RuntimeError("Unexpected search editor")
    marker="POCO-QA-"+uuid.uuid4().hex[:8]
    pending=u.BASE/"visual-focus-pending.json"
    if pending.exists():raise RuntimeError("Previous test pending; inspect before editing")
    with pending.open("x") as f:json.dump({"package":pkg,"view_id":editor.view_id,"marker":marker},f)
    editor.replace(marker,expected="")
    editor.replace("",expected=marker)
    pending.unlink()
    return {"status":"PASS",**metrics,"input_verified":True,"cleanup_verified":True,"submitted":False}
def chrome_blank_search(c):
    pkg="com.android.chrome"
    a=rt.open_app(pkg,c)
    f=ad.stable(a)
    selector=lambda n:n.get("editable") and n.get("showing_hint") and n.get("view_id")==pkg+":id/search_box_text"
    blank_entry=candidates(f,selector)
    focused=[n for n in f["nodes"] if n.get("editable") and n.get("focused") and n.get("view_id")==pkg+":id/url_bar" and ir.value(n)==""]
    if len(blank_entry)!=1 and len(focused)!=1:raise RuntimeError("Verified blank Chrome editor required; do not overwrite existing page")
    return test_search(c,pkg,selector)
def selftest():
    f={"geometry":{"window_bounds_verified":True,"display_id":0,"window_bounds":[100,200,500,800]}}
    d={"coordinate_mapping_verified":True,"image_bounds_screen":[100,200,500,800],"width":400,"height":600}
    assert mapping(f,d)==[100,200,500,800]
    assert roi_for([200,350,400,650],[100,200,500,800])==(.25,.25,.75,.75)
    for bad in ({**d,"coordinate_mapping_verified":False},{**d,"width":399}):
        try:mapping(f,bad);assert False
        except RuntimeError:pass
    try:roi_for([0,0,100,200],[100,200,500,800]);assert False
    except RuntimeError:pass
    try:unique({"nodes":[{},{}]},lambda n:True);assert False
    except RuntimeError:pass
    print(json.dumps({"mock_checks":6,"status":"PASS"}))
def suite():
    rows=[]
    with open(u.BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        with rt.Session() as s:
            for pkg,selector in [
                ("com.mi.android.globalFileexplorer",lambda n:n.get("clickable") and n.get("description")=="Tìm kiếm"),
                ("com.google.android.apps.nbu.files",lambda n:n.get("editable") and n.get("view_id")=="com.google.android.apps.nbu.files:id/search_bar" and n.get("showing_hint"))]:
                t=time.monotonic()
                try:d=test_search(s.call,pkg,selector)
                except Exception as e:d={"status":"UNVERIFIED","reason":str(e)[:160]}
                row={"package":pkg,**d,"ms":round((time.monotonic()-t)*1000)};rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
    rt.receipt(rows)
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest()
    elif sys.argv[1:]==["--suite"]:suite()
    else:sys.exit("Use --selftest or --suite")
