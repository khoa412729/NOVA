"""Bounded verified input operations, no automatic submission or uncertain retries."""
import json, time, fcntl, sys, os, math
import ui_agent as u, universal_runtime as rt, workflow
FIXTURE="com.mobilemcp.pro"
HINT="POCO_TEST_INPUT"
def input_timeout(name,default,explicit=None):
    raw=os.environ.get("POCO_"+name,default) if explicit is None else explicit
    if isinstance(raw,bool):raise ValueError("Invalid input observation budget")
    value=float(raw)
    if not math.isfinite(value) or value<=0:raise ValueError("Invalid input observation budget")
    return value
def utf16_length(t):return len(t.encode("utf-16-le"))//2
def value(n):
    t=n.get("text","")
    return "" if n.get("showing_hint") or (not t or t==n.get("hint") and not n.get("focused")) else t
def geometry_ready(f,n):
    g=f.get("geometry",{});size=g.get("display_size",[]);b=g.get("window_bounds",[]);r=g.get("root_bounds",[]);q=n.get("bounds",[])
    if not g.get("window_bounds_verified") or g.get("display_id")!=0 or len(size)!=2 or len(b)!=4 or len(r)!=4 or len(q)!=4:return False
    w,h=size
    if not (0<=b[0]<b[2]<=w and 0<=b[1]<b[3]<=h):return False
    if not (b[0]<=r[0]<r[2]<=b[2] and b[1]<=r[1]<r[3]<=b[3]):return False
    return b[0]<=q[0]<q[2]<=b[2] and b[1]<=q[1]<q[3]<=b[3]
# Old protocol 1 did not mark truncation at 600 UTF-16 units.
LEGACY_READBACK_LIMIT=599
def edit_payload(expected,text,span,*,limit=None):
    for s in (expected,text):
        if not isinstance(s,str) or (limit is not None and utf16_length(s)>limit) or any(ord(c)<32 and c not in "\n\t" for c in s):
            raise ValueError("Unsupported or oversized editor text")
    raw=expected.encode("utf-16-le")
    if span=="all":start,end=0,len(raw)//2
    else:
        import re
        if not isinstance(span,str) or not re.fullmatch(r"[0-9]+:[0-9]+",span):raise ValueError("Invalid UTF-16 range")
        start,end=map(int,span.split(":"))
    if not 0<=start<=end<=len(raw)//2:raise ValueError("Range outside text")
    try:target=(raw[:2*start]+text.encode("utf-16-le")+raw[2*end:]).decode("utf-16-le")
    except UnicodeError:raise ValueError("Range splits Unicode surrogate")
    if limit is not None and utf16_length(target)>limit:raise ValueError("Target exceeds verified readback limit")
    return target,start+utf16_length(text)
class ExactFocusedEditor:
    # No implicit opening, click, navigation, clipboard or keyboard changes.
    def __init__(self,a,view_id):
        self.a=a;self.view_id=view_id;self.window=None;self.binding=None
    def observe(self):
        f=self.a.observe(True)
        if f.get("truncated") or f.get("sensitive_fields_omitted"):raise RuntimeError("Incomplete or sensitive editor window")
        if self.window is not None and f["window"]!=self.window:raise RuntimeError("Editor window changed")
        self.window=f["window"]
        focused=[n for n in f["nodes"] if n.get("editable") and n.get("focused")]
        matches=[n for n in f["nodes"] if n.get("editable") and n.get("view_id")==self.view_id]
        if len(focused)!=1 or len(matches)!=1 or focused[0]!=matches[0]:raise RuntimeError("Focused editor identity not unique")
        n=matches[0]
        size=utf16_length(n.get("text",""))
        self.capacity=LEGACY_READBACK_LIMIT
        if "edit_readback_capacity" in n:
            cap=n.get("edit_readback_capacity")
            if type(cap) is not int or cap<1 or n.get("text_complete") is not True or type(n.get("text_length_utf16")) is not int or n["text_length_utf16"]!=size or size>cap:
                raise RuntimeError("Editor text may be truncated")
            self.capacity=cap
        elif size>LEGACY_READBACK_LIMIT:raise RuntimeError("Editor text may be truncated")
        key=(n.get("class"),n.get("view_id"))
        if self.binding is not None and key!=self.binding:raise RuntimeError("Editor identity changed")
        self.binding=key
        if not n.get("enabled") or not geometry_ready(f,n) or 2097152 not in n.get("input_actions",[]):raise RuntimeError("Editor capability unverified")
        self.layout=(json.dumps(f["geometry"],sort_keys=True),tuple(n["bounds"]))
        return n
    def await_ready(self,expected,timeout=None):
        # Only before dispatch. An identified editor may not advertise SET_TEXT
        # during IME/window transition. Never click, re-focus or retry an edit.
        deadline=time.monotonic()+input_timeout("EDITOR_READY_SECONDS",2.5,timeout);previous=None
        while time.monotonic()<deadline:
            try:n=self.observe()
            except RuntimeError as err:
                if str(err)!="Editor capability unverified":raise
                f=self.a.frame
                hits=[n for n in f["nodes"] if n.get("editable") and n.get("focused") and n.get("view_id")==self.view_id]
                if len(hits)!=1 or value(hits[0])!=expected or not hits[0].get("enabled"):raise RuntimeError("Editor changed or disabled before dispatch")
                previous=None;time.sleep(.12);continue
            if value(n)!=expected:raise RuntimeError("Unexpected existing text")
            key=(self.window,self.binding,self.layout,n.get("selection_start"),n.get("selection_end"),tuple(n.get("input_actions",[])))
            if key==previous:return n
            previous=key;time.sleep(.12)
        raise RuntimeError("Editor readiness timeout; no dispatch")
def focused_edit(c,package,view_id,expected,text,span,*,pending=None):
    # Selection offsets are explicit UTF-16 ranges in the verified original.
    target,cursor=edit_payload(expected,text,span,limit=None)
    if pending is None:pending=u.BASE/"visual-focus-pending.json"
    if pending.exists():raise RuntimeError("Pending input recovery")
    if c("ui-current").get("package")!=package:raise RuntimeError("Expected foreground app absent")
    capacity=max(utf16_length(target),utf16_length(expected),utf16_length(text))
    budget=u.observation_budget()
    if capacity>2000 and "editor_units" not in budget:budget["editor_units"]=capacity
    e=ExactFocusedEditor(u.Agent(package,c,budget=budget),view_id)
    n=e.await_ready(expected)
    if max(utf16_length(target),utf16_length(expected),utf16_length(text))>e.capacity:raise RuntimeError("Backend exact readback capacity insufficient; no dispatch")
    if target==expected:return {"status":"ALREADY_DONE","verified":True,"actions":0,"method":"accessibility_set_text","submitted":False}
    if span!="all" and 131072 not in n.get("input_actions",[]):raise RuntimeError("Cursor placement capability unavailable")
    import hashlib,os
    digest=lambda s:hashlib.sha256(s.encode("utf-8")).hexdigest()
    # Keep only hashes in the write-ahead intent. Any uncertain edit requires
    # reconciliation; never replay or automatically erase another editor.
    with pending.open("x") as f:
        json.dump({"purpose":"focused_edit","package":package,"view_id":view_id,"window":e.window,"before_sha256":digest(expected),"after_sha256":digest(target)},f)
        f.flush();os.fsync(f.fileno())
    fd=os.open(pending.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    e.a.act("set_text",n["id"],effect="edit",text=target)
    def readback(predicate):
        deadline=time.monotonic()+input_timeout("EDITOR_READBACK_SECONDS",3);previous=None
        while time.monotonic()<deadline:
            current=e.observe()
            # Search controls can legitimately resize on entry/clear.
            # Require stable new geometry on the same unique focused editor.
            if predicate(current):
                key=(e.layout,value(current),current.get("selection_start"),current.get("selection_end"))
                if key==previous:return current
                previous=key
            else:previous=None
            time.sleep(.12)
        raise RuntimeError("Input outcome unverified; no retry")
    n=readback(lambda n:value(n)==target)
    actions=1
    if span!="all" and (n.get("selection_start"),n.get("selection_end"))!=(cursor,cursor):
        e.a.act("select_text",n["id"],effect="edit",start=cursor,end=cursor)
        actions+=1
        readback(lambda n:value(n)==target and (n.get("selection_start"),n.get("selection_end"))==(cursor,cursor))
    pending.unlink()
    return {"status":"PASS","verified":True,"actions":actions,"method":"accessibility_set_text","submitted":False}
REVIEWED_SEARCH_EDITORS={
    "com.google.android.youtube":"com.google.android.youtube:id/search_edit_text",
    "com.google.android.apps.maps":"com.google.android.apps.maps:id/search_omnibox_edit_text",
}
SEARCH_PREACTION_ERRORS={
    "Search editor not reviewed","Search query changed; no dispatch",
    "Search selection unavailable","Search focus changed; no dispatch",
    "Search IME binding unavailable; no dispatch",
    "IME does not advertise standard Search; no dispatch",
    "Search context changed; no dispatch","Search native readback unavailable; no dispatch",
    "Search readback mismatch; no dispatch","Observation expired; observe again",
    "Window geometry changed; observe again","Node changed; observe again",
    "Incomplete observation; no dispatch","Sensitive window",
}
def submit_reviewed_search(c,package,view_id,query,destination,*,pending=None,timeout=None):
    """One explicit public search; no generic Enter, messaging or replay.
    Preserve a hash-only pending intent if dispatch/outcome is uncertain.
    """
    if REVIEWED_SEARCH_EDITORS.get(package)!=view_id or not isinstance(query,str) or not query.strip() or utf16_length(query)>240 or any(ord(x)<32 or ord(x)==127 for x in query):
        raise ValueError("Search scope not reviewed")
    timeout=input_timeout("SEARCH_VERIFY_SECONDS",7,timeout)
    if c("core").get("reviewed_ime_search") is not True:raise RuntimeError("Reviewed search capability unavailable")
    if pending is None:pending=u.BASE/"visual-focus-pending.json"
    if pending.exists():raise RuntimeError("Pending input recovery")
    if c("ui-current").get("package")!=package:raise RuntimeError("Expected foreground app absent")
    a=u.Agent(package,c);e=ExactFocusedEditor(a,view_id)
    n=e.observe();layout=e.layout
    if value(n)!=query or destination(a.frame):raise RuntimeError("Unexpected query or destination already present")
    time.sleep(.12);n=e.observe()
    if value(n)!=query or layout!=e.layout or destination(a.frame):raise RuntimeError("Search state changed before dispatch")
    import hashlib,os
    with pending.open("x") as f:
        json.dump({"purpose":"reviewed_public_search","package":package,"view_id":view_id,"window":e.window,"query_sha256":hashlib.sha256(query.encode()).hexdigest()},f);f.flush();os.fsync(f.fileno())
    fd=os.open(pending.parent,os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)
    try:a.act("ime_search",n["id"],effect="navigate",expected_query=query)
    except RuntimeError as err:
        if str(err) in SEARCH_PREACTION_ERRORS:pending.unlink()
        raise
    try:f=rt.settled_window(a,True,lambda z:z.get("package")==package and destination(z),timeout=timeout)
    except RuntimeError as err:raise RuntimeError("Search dispatched; destination unverified; no replay") from err
    if not rt.geometry_valid(f) or not destination(f):raise RuntimeError("Search destination unverified")
    pending.unlink()
    return f
class Editor:
    def __init__(self,a,hint,view_id=None,require_fixture=False):
        self.a=a;self.hint=hint;self.view_id=view_id;self.window=None;self.require_fixture=require_fixture
    def observe(self):
        f=self.a.observe(True)
        if f.get("sensitive_fields_omitted"):raise RuntimeError("Sensitive input window")
        if self.require_fixture and not any(n.get("text")=="POCO TEST LAB" for n in f["nodes"]):raise RuntimeError("Fixture not verified")
        if self.window is not None and f["window"]!=self.window:raise RuntimeError("Editor window changed")
        self.window=f["window"]
        hits=[n for n in f["nodes"] if n.get("editable") and n.get("enabled",True) and n.get("hint")==self.hint and (self.view_id is None or n.get("view_id")==self.view_id)]
        if len(hits)!=1:raise RuntimeError("Editor absent or ambiguous")
        return hits[0]
    def await_state(self,predicate,timeout=2.5,diagnostic=False):
        deadline=time.monotonic()+timeout
        n=None
        while time.monotonic()<deadline:
            n=self.observe()
            if predicate(n):return n
            time.sleep(.12)
        detail=""
        if diagnostic and self.require_fixture and n is not None:
            detail="; fixture length="+str(utf16_length(value(n)))+" selection="+str((n.get("selection_start"),n.get("selection_end")))+" focused="+str(bool(n.get("focused")))
        raise RuntimeError("Input outcome unverified; no retry"+detail)
    def stable_editor(self):
        previous=None;count=0
        for _ in range(18):
            n=self.observe();f=self.a.frame
            key=(f["window"],f.get("geometry"),n.get("bounds"),n.get("focused"),n.get("view_id"))
            count=count+1 if geometry_ready(f,n) and key==previous else (1 if geometry_ready(f,n) else 0)
            if count>=3:return n
            previous=key;time.sleep(.16)
        raise RuntimeError("Editor geometry not stable")
    def focus(self):
        n=self.observe()
        if n.get("focused"):return n
        if self.require_fixture and self.a.pkg==FIXTURE:
            # Explicit semantic focus avoids a coordinate gesture on a changing screen.
            for attempt in range(2):
                n=self.stable_editor()
                if n.get("focused"):return n
                try:self.a.act("focus_input",n["id"],effect="edit");break
                except RuntimeError as err:
                    if attempt or str(err) not in {"Window geometry changed; observe again","Node changed; observe again","Observation expired; observe again"}:raise
            return self.await_state(lambda n:n.get("focused"))
        try:self.a.act("click",n["id"])
        except RuntimeError as e:
            # Only pre-action rejection or explicit action rejection; never retry a timeout.
            if str(e) not in {"Action rejected; observe again","Node changed; observe again","Window geometry changed; observe again"}:raise
            n=self.observe()
            if n.get("focused"):return n
            b=n["bounds"]
            self.a.act("tap_xy",x=(b[0]+b[2])/2,y=(b[1]+b[3])/2)
        return self.await_state(lambda n:n.get("focused"))
    def replace(self,t,expected=None):
        n=self.observe()
        if expected is not None and value(n)!=expected:raise RuntimeError("Unexpected existing text")
        if value(n)==t:return {"status":"ALREADY_DONE","actions":0}
        self.a.act("set_text",n["id"],effect="edit",text=t)
        self.await_state(lambda n:value(n)==t or not t and n.get("text") in ("",self.hint))
        return {"status":"PASS","actions":1,"method":"accessibility_set_text"}
    def select(self,start,end):
        self.focus();n=self.stable_editor() if self.require_fixture else self.observe()
        if not n.get("focused"):raise RuntimeError("Focus lost")
        if not 0<=start<=end<=utf16_length(value(n)):raise ValueError("Selection")
        if (n.get("selection_start"),n.get("selection_end"))==(start,end):return
        self.a.act("select_text",n["id"],effect="edit",start=start,end=end)
        self.await_state(lambda n:n.get("selection_start")==start and n.get("selection_end")==end)
    def commit(self,t,expected):
        self.focus();n=self.stable_editor() if self.require_fixture else self.observe()
        if not n.get("focused"):raise RuntimeError("Focus lost")
        # Verify the selected range against the expected edit before dispatch.
        start,end=n.get("selection_start"),n.get("selection_end")
        raw=value(n).encode("utf-16-le")
        if not isinstance(start,int) or not isinstance(end,int) or not 0<=start<=end<=len(raw)//2:
            raise RuntimeError("Selection unavailable before commit")
        try:calculated=(raw[:2*start]+t.encode("utf-16-le")+raw[2*end:]).decode("utf-16-le")
        except UnicodeError:raise RuntimeError("Selection splits Unicode surrogate")
        if calculated!=expected:raise RuntimeError("Selection or editor content changed before commit")
        ack=self.native_action("commit_input",n,text=t)
        native=ack.get("native_readback_verified") if isinstance(ack,dict) else None
        # Poll readback only; do not replay an asynchronous edit.
        try:self.await_state(lambda n:value(n)==expected,timeout=4.0,diagnostic=True)
        except RuntimeError as err:
            if self.require_fixture and native is not None:
                raise RuntimeError(str(err)+"; native_readback="+str(native)) from err
            raise
        if native is not None:return {"native_readback_verified":native,"accessibility_readback_verified":True}
    def commit_verified(self,t,original,selection):
        # Production editing uses the existing verified, non-submitting editor.
        # The native fixture keeps its explicit test contract.
        if not self.require_fixture:return self.replace_selected_accessibility(t,original,selection)
        if self.a.pkg!=FIXTURE:raise RuntimeError("Fixture identity mismatch")
        start,end=selection
        n=self.stable_editor()
        if not n.get("focused") or value(n)!=original or (n.get("selection_start"),n.get("selection_end"))!=(start,end):
            raise RuntimeError("Editor state changed before routing")
        raw=original.encode("utf-16-le")
        if not 0<=start<=end<=len(raw)//2:raise ValueError("Selection")
        try:target=(raw[:2*start]+t.encode("utf-16-le")+raw[2*end:]).decode("utf-16-le")
        except UnicodeError:raise RuntimeError("Selection splits Unicode surrogate")
        if utf16_length(target)>2000 or utf16_length(t)>1000:raise ValueError("Input budget")
        try:
            result=self.commit(t,target)
        except RuntimeError as err:
            if str(err)!="Native input readback unavailable; no dispatch":raise
            n=self.stable_editor()
            if not n.get("focused") or value(n)!=original or (n.get("selection_start"),n.get("selection_end"))!=(start,end):
                raise RuntimeError("Editor changed after native rejection; no fallback") from err
            result=self.replace_selected_accessibility(t,original,selection)
            return dict(result,native_preflight_rejected=True)
        cursor=start+utf16_length(t)
        self.await_state(lambda n:value(n)==target and n.get("selection_start")==cursor and n.get("selection_end")==cursor)
        return dict(result or {},method="native_commit",verified=True,native_preflight_rejected=False)
    def replace_selected_accessibility(self,t,expected,selection):
        fixture=self.require_fixture and self.a.pkg==FIXTURE
        if self.require_fixture and not fixture:raise RuntimeError("Fixture identity mismatch")
        if not fixture:
            n=self.observe()
            if not self.view_id or n.get("view_id")!=self.view_id or not n.get("focused") or value(n)!=expected:
                raise RuntimeError("External editor identity or content unverified")
            if (n.get("selection_start"),n.get("selection_end"))!=selection:
                raise RuntimeError("Selection changed")
            start,end=selection
            return focused_edit(self.a.call,self.a.pkg,self.view_id,expected,t,f"{start}:{end}")
        n=self.stable_editor()
        if not n.get("focused") or value(n)!=expected:raise RuntimeError("Editor content or focus changed")
        start,end=selection
        if (n.get("selection_start"),n.get("selection_end"))!=(start,end):raise RuntimeError("Selection changed")
        raw=expected.encode("utf-16-le")
        if not 0<=start<=end<=len(raw)//2:raise ValueError("Selection")
        try:target=(raw[:2*start]+t.encode("utf-16-le")+raw[2*end:]).decode("utf-16-le")
        except UnicodeError:raise RuntimeError("Selection splits Unicode surrogate")
        if utf16_length(target)>2000:raise ValueError("Input budget")
        if target!=expected:
            self.a.act("set_text",n["id"],effect="edit",text=target)
            self.await_state(lambda n:value(n)==target)
        cursor=start+utf16_length(t)
        self.select(cursor,cursor)
        self.await_state(lambda n:value(n)==target and n.get("selection_start")==cursor and n.get("selection_end")==cursor)
        return {"method":"accessibility_selected_replace","native_input_connection":False,"verified":True,"fixture_only":fixture}
    def native_action(self,action,n,**args):
        original=value(n);selection=(n.get("selection_start"),n.get("selection_end"))
        # Fixture only. A fresh read-only preflight may recover after the
        # Android connection has settled. Never replay a dispatched edit.
        key=(n.get("view_id"),n.get("class"),n.get("bounds"))
        frame=getattr(self.a,"frame",None)
        identity=(frame.get("window"),frame.get("geometry")) if frame else None
        try:return self.a.act(action,n["id"],effect="edit",**args)
        except RuntimeError as err:
            if (not self.require_fixture or getattr(self.a,"pkg",None)!=FIXTURE
                or str(err)!="Native input readback unavailable; no dispatch" or identity is None):raise
        time.sleep(.65)
        fresh=self.stable_editor();f=self.a.frame
        if (not geometry_ready(f,fresh) or not fresh.get("focused") or value(fresh)!=original
            or (fresh.get("selection_start"),fresh.get("selection_end"))!=selection
            or (fresh.get("view_id"),fresh.get("class"),fresh.get("bounds"))!=key
            or (f.get("window"),f.get("geometry"))!=identity):
            raise RuntimeError("Editor changed after native preflight; no dispatch")
        return self.a.act(action,fresh["id"],effect="edit",**args)
    def key(self,key,predicate):
        self.focus();n=self.stable_editor() if self.require_fixture else self.observe()
        if not n.get("focused"):raise RuntimeError("Focus lost")
        self.native_action("input_key",n,key=key)
        self.await_state(predicate)
def suite():
    results=[]
    def check(name,fn):
        start=time.monotonic()
        try:
            details=fn() or {}
            out={"test":name,"status":"PASS","details":details}
        except Exception as e:out={"test":name,"status":"FAIL","reason":str(e)[:160]}
        out["ms"]=round((time.monotonic()-start)*1000);results.append(out);print(json.dumps(out,ensure_ascii=False),flush=True)
        return out["status"]=="PASS"
    with rt.Session() as s:
        core=s.call("core");new=core.get("input_connection",False)
        workflow.call("open-fixture",{"input_lab":True} if new else None)
        e=Editor(u.Agent(FIXTURE,s.call),HINT,require_fixture=True)
        # Bounded read-only readiness checks before any editing.
        rt.settled_window(e.a,True,lambda f:any(n.get("text")=="POCO TEST LAB" for n in f["nodes"]) and sum(n.get("editable") and n.get("hint")==HINT for n in f["nodes"])==1)
        e.observe()
        # Test lab only, no private application drafts are overwritten.
        if check("focus",lambda:{"focused":e.focus()["focused"]}):
            if check("unicode",lambda:e.replace("Tiếng Việt: ă â ê ô ơ ư đ")) and check("special",lambda:e.replace("A&B + 50% @ # ! 😀",expected="Tiếng Việt: ă â ê ô ơ ư đ")):
                if new:
                    if check("multiline",lambda:e.replace("Dòng 1\nDòng 2")):
                        if check("selection",lambda:e.select(0,4)):
                            if check("commit_selected_text",lambda:e.commit("Hàng","Hàng 1\nDòng 2")):
                                if check("cursor_end",lambda:e.select(utf16_length("Hàng 1\nDòng 2"),utf16_length("Hàng 1\nDòng 2"))):
                                    if check("backspace",lambda:e.key("backspace",lambda n:value(n)=="Hàng 1\nDòng ")):
                                        if check("left",lambda:e.key("left",lambda n:n.get("selection_start")==utf16_length("Hàng 1\nDòng ")-1)):
                                            check("right",lambda:e.key("right",lambda n:n.get("selection_start")==utf16_length("Hàng 1\nDòng ")))
                                            check("enter",lambda:e.key("enter",lambda n:value(n)=="Hàng 1\nDòng \n"))
                else:
                    check("replace",lambda:e.replace("POCO_123"))
        check("clear_fixture",lambda:e.replace(""))
    rt.receipt(results)
    print(json.dumps({"pass":sum(x["status"]=="PASS" for x in results),"total":len(results),"native_input_connection":new,"native_input_revision":core.get("native_input_revision",1),"no_submission":True}),flush=True)
def accessibility_suite():
    rows=[]
    def check(name,fn):
        t=time.monotonic()
        try:row={"test":name,"status":"PASS","details":fn() or {}}
        except Exception as e:row={"test":name,"status":"FAIL","reason":str(e)[:160]}
        row["ms"]=round((time.monotonic()-t)*1000);rows.append(row);print(json.dumps(row),flush=True)
        return row["status"]=="PASS"
    with rt.Session() as s:
        if s.call("core").get("native_input_revision")!=2:raise RuntimeError("Core revision mismatch")
        workflow.call("open-fixture",{"input_lab":True})
        e=Editor(u.Agent(FIXTURE,s.call),HINT,require_fixture=True)
        rt.settled_window(e.a,True,lambda f:any(n.get("text")=="POCO TEST LAB" for n in f["nodes"]) and sum(n.get("editable") and n.get("hint")==HINT for n in f["nodes"])==1)
        e.observe()
        original="Dòng 1\nDòng 2"
        known={"",original,"Hàng 1\nDòng 2","Hàng 1\nDòng ","Hàng 1\nDòng \n"}
        try:
            e.focus();e.replace(original,expected="");e.select(0,4)
            if check("selected_replace",lambda:e.replace_selected_accessibility("Hàng",original,(0,4))):
                original="Hàng 1\nDòng 2";end=utf16_length(original)
                if check("select_last_character",lambda:e.select(end-1,end)):
                    if check("delete_last_character",lambda:e.replace_selected_accessibility("",original,(end-1,end))):
                        original="Hàng 1\nDòng ";end=utf16_length(original)
                        check("insert_newline",lambda:e.replace_selected_accessibility("\n",original,(end,end)))
        finally:
            def cleanup():
                v=value(e.observe())
                if v not in known:raise RuntimeError("Unexpected fixture content; no overwrite")
                e.replace("",expected=v)
                if value(e.observe())!="":raise RuntimeError("Fixture not empty")
                return {"verified":True}
            check("cleanup_fixture",cleanup)
    rt.receipt(rows)
    print(json.dumps({"pass":sum(x["status"]=="PASS" for x in rows),"total":len(rows),"native_input_connection":False,"fixture_only":True}),flush=True)
def routed_suite():
    rows=[]
    with rt.Session() as s:
        if s.call("core").get("native_input_revision")!=2:raise RuntimeError("Core revision mismatch")
        workflow.call("open-fixture",{"input_lab":True})
        e=Editor(u.Agent(FIXTURE,s.call),HINT,require_fixture=True)
        rt.settled_window(e.a,True,lambda f:any(n.get("text")=="POCO TEST LAB" for n in f["nodes"]) and sum(n.get("editable") and n.get("hint")==HINT for n in f["nodes"])==1)
        original="Dòng 1\nDòng 2"
        cases=[("selected_replace","Hàng",(0,4),"Hàng 1\nDòng 2"),("insert_unicode"," 😀",(6,6),"Hàng 1 😀\nDòng 2"),("remove_emoji","",(6,9),"Hàng 1\nDòng 2"),("insert_newline","\n",(0,0),"\nHàng 1\nDòng 2")]
        known={"",original,*[x[3] for x in cases]}
        try:
            e.focus();e.replace(original,expected="")
            for name,t,selection,target in cases:
                e.select(*selection)
                result=e.commit_verified(t,original,selection)
                if value(e.observe())!=target:raise RuntimeError("Independent routed readback mismatch")
                row={"test":name,"status":"PASS","details":result}
                rows.append(row);print(json.dumps(row,ensure_ascii=False),flush=True)
                original=target
        finally:
            v=value(e.observe())
            if v not in known:raise RuntimeError("Unexpected fixture content; no overwrite")
            e.replace("",expected=v)
            if value(e.observe())!="":raise RuntimeError("Cleanup not verified")
        rt.receipt(rows)
        print(json.dumps({"status":"PASS","passed":len(rows),"expected":len(cases),"cleanup_verified":True,"native":sum(x["details"]["method"]=="native_commit" for x in rows),"fallback":sum(x["details"]["method"]=="accessibility_selected_replace" for x in rows),"fixture_only":True}),flush=True)
def selftest():
    class MockEditor(Editor):
        def __init__(self,n):
            self.n=n;self.require_fixture=True;self.actions=0;self.a=self
        def focus(self):return self.n
        def stable_editor(self):return self.n
        def act(self,*a,**k):self.actions+=1
        def await_state(self,*a,**k):return self.n
    n={"id":"fixture","focused":True,"text":"Dòng 1\nDòng 2","selection_start":0,"selection_end":4}
    e=MockEditor(n);e.commit("Hàng","Hàng 1\nDòng 2");assert e.actions==1
    for node in (dict(n,selection_start=4,selection_end=4),dict(n,text="😀",selection_start=1,selection_end=1)):
        e=MockEditor(node)
        try:e.commit("Hàng","Hàng 1\nDòng 2");assert False
        except RuntimeError:assert e.actions==0
    class MockRoute(Editor):
        def __init__(self,err=None,changed=False,pkg=FIXTURE):
            self.a=self;self.pkg=pkg;self.require_fixture=True
            self.n=dict(n);self.err=err;self.changed=changed;self.native=0;self.fallback=0
        def stable_editor(self):return dict(self.n)
        def commit(self,t,target):
            self.native+=1
            if self.err:
                if self.changed:self.n["text"]="changed"
                raise RuntimeError(self.err)
            self.n.update(text=target,selection_start=4,selection_end=4)
            return {"native_readback_verified":True}
        def await_state(self,predicate,*args,**kwargs):
            assert predicate(self.n);return self.n
        def replace_selected_accessibility(self,t,original,selection):
            assert original==self.n["text"] and selection==(0,4)
            self.fallback+=1
            return {"method":"accessibility_selected_replace","verified":True}
    original=n["text"];selection=(0,4)
    e=MockRoute();assert e.commit_verified("Hàng",original,selection)["method"]=="native_commit" and (e.native,e.fallback)==(1,0)
    e=MockRoute("Native input readback unavailable; no dispatch");assert e.commit_verified("Hàng",original,selection)["native_preflight_rejected"] and (e.native,e.fallback)==(1,1)
    for err in ("Timeout; outcome uncertain","Native input and Accessibility disagree; no dispatch"):
        e=MockRoute(err)
        try:e.commit_verified("Hàng",original,selection);assert False
        except RuntimeError:assert (e.native,e.fallback)==(1,0)
    e=MockRoute("Native input readback unavailable; no dispatch",changed=True)
    try:e.commit_verified("Hàng",original,selection);assert False
    except RuntimeError:assert (e.native,e.fallback)==(1,0)
    e=MockRoute(pkg="com.other")
    try:e.commit_verified("Hàng",original,selection);assert False
    except RuntimeError:assert (e.native,e.fallback)==(0,0)
    assert edit_payload("A😀B","Việt","1:3")==("AViệtB",5)
    assert edit_payload("abc","x","all")==("x",1)
    assert edit_payload("abc","","1:2")==("ac",1)
    assert edit_payload("a"*600,"b"*600,"all")==("b"*600,600)
    try:edit_payload("","x"*600,"all",limit=LEGACY_READBACK_LIMIT);assert False
    except ValueError:pass
    for args in (("A😀B","x","1:2"),("abc","x","4:4"),("abc","\x00","all")):
        try:edit_payload(*args);assert False
        except ValueError:pass
    import tempfile,pathlib
    pkg="test.app";vid="test.app:id/editor"
    geo={"window_bounds_verified":True,"display_id":0,"display_size":[100,100],"window_bounds":[0,0,100,100],"root_bounds":[0,0,100,100]}
    def mock_run(*,before="abc",expected="abc",ambiguous=False,sensitive=False,truncated=False,wrong=False,uncertain=False,noop=False,transient=False,transient_changed=False):
        state={"text":before,"calls":0,"cursor":len(before),"observations":0}
        def call(op,params=None):
            if op=="ui-current":return {"package":"other.app" if wrong else pkg}
            if op=="observe":
                n={"id":"n0","class":"android.widget.EditText","view_id":vid,"editable":True,"focused":True,"enabled":True,"text":state["text"],"bounds":[10,10,90,50],"input_actions":[2097152,131072],"selection_start":state["cursor"],"selection_end":state["cursor"]}
                state["observations"]+=1
                if transient and state["observations"]==1:n["input_actions"]=[]
                if transient_changed and state["observations"]==2:n["text"]="other"
                return {"package":pkg,"window":7,"snapshot":"s","geometry":geo,"nodes":[n]+([dict(n,id="n1")] if ambiguous else []),"truncated":truncated,"sensitive_fields_omitted":sensitive}
            assert op=="act";state["calls"]+=1
            if uncertain:raise RuntimeError("Timeout; outcome uncertain")
            if params["action"]=="set_text":state.update(text=params["text"],cursor=len(params["text"]))
            else:state["cursor"]=params["start"]
            return {"performed":True}
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/"pending.json"
            try:r=focused_edit(call,pkg,vid,expected,"b" if noop else "Việt","1:2",pending=p)
            except RuntimeError:r={"status":"BLOCKED"}
            return r,state["calls"],p.exists(),state["text"]
    r,c,p,t=mock_run();assert r["verified"] and c==2 and not p and t=="aViệtc"
    r,c,p,t=mock_run(noop=True);assert r["status"]=="ALREADY_DONE" and c==0 and not p
    for k in ("ambiguous","sensitive","truncated","wrong"):
        r,c,p,t=mock_run(**{k:True});assert r["status"]=="BLOCKED" and c==0 and not p
    r,c,p,t=mock_run(expected="wrong");assert r["status"]=="BLOCKED" and c==0 and not p
    r,c,p,t=mock_run(uncertain=True);assert r["status"]=="BLOCKED" and c==1 and p
    r,c,p,t=mock_run(transient=True);assert r["verified"] and c==2 and not p and t=="aViệtc"
    r,c,p,t=mock_run(transient=True,transient_changed=True);assert r["status"]=="BLOCKED" and c==0 and not p
    class NativeMock(Editor):
        def __init__(self,err,changed=False):
            self.a=self;self.pkg=FIXTURE;self.require_fixture=True;self.calls=0;self.err=err;self.changed=changed
            self.frame={"window":7,"geometry":geo,"package":FIXTURE,"nodes":[]}
            self.n={"id":"n1","view_id":"fixture:id/edit","class":"android.widget.EditText","bounds":[10,10,90,50],"focused":True,"text":"abc","selection_start":1,"selection_end":1}
            self.frame["nodes"]=[self.n]
        def act(self,*args,**kwargs):
            self.calls+=1
            if self.calls==1:raise RuntimeError(self.err)
            return {"performed":True}
        def stable_editor(self):return dict(self.n,text="changed" if self.changed else "abc")
    import unittest.mock as um
    with um.patch("time.sleep",lambda _:None):
        e=NativeMock("Native input readback unavailable; no dispatch");assert e.native_action("commit_input",e.n,text="x")["performed"] and e.calls==2
        for err,changed in [("Native input readback unavailable; no dispatch",True),("Timeout; outcome uncertain",False),("Native input and Accessibility disagree; no dispatch",False)]:
            e=NativeMock(err,changed)
            try:e.native_action("commit_input",e.n,text="x");assert False
            except RuntimeError:assert e.calls==1
    print(json.dumps({"status":"PASS","checks":31,"mock":True}))
if __name__=="__main__":
    if sys.argv[1:]==["--selftest"]:selftest();sys.exit(0)
    if sys.argv[1:] not in (["--suite"],["--accessibility-suite"],["--routed-suite"]):sys.exit("Use --suite, --accessibility-suite, --routed-suite or --selftest")
    with open(u.BASE/"workflow.lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (u.BASE/"visual-focus-pending.json").exists():raise RuntimeError("Pending input recovery")
        ({"--accessibility-suite":accessibility_suite,"--routed-suite":routed_suite,"--suite":suite}[sys.argv[1]])()
