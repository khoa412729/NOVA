"""Explicit secondary-display adapter for POCO. Official scrcpy + paired ADB.
Owns only its child processes and test stream. No scheduler, automatic input,
fallback to display zero, or implicit device selection.
"""
import json, os, re, subprocess, tempfile, time, struct, zlib, secrets
from pathlib import Path
import local_vision as lv

# Shared server artifact for the two existing virtual-display transports.
FOCUS_SERVER=Path(__file__).resolve().with_name("scrcpy-focus-server")

def adb(serial,*args,timeout=7):
    p=subprocess.run(["adb","-s",serial,*args],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=timeout)
    if p.returncode:raise RuntimeError((p.stderr or p.stdout).strip()[:200])
    return p.stdout

def displays(serial):
    return {int(s.strip()) for s in adb(serial,"shell","cmd display get-displays -i").splitlines() if s.strip().isdigit()}

def activities(serial):
    out={};display=None
    for line in adb(serial,"shell","dumpsys activity activities").splitlines():
        m=re.search(r"Display #(\d+)",line)
        if m:display=int(m[1])
        if display is not None and "topResumedActivity=" in line:
            m=re.search(r"\bu\d+ ([\w.]+)/",line)
            if m:out[display]=m[1]
    return out

def png(rgb):
    w,h,b=rgb
    def chunk(t,x):return struct.pack(">I",len(x))+t+x+struct.pack(">I",zlib.crc32(t+x)&0xffffffff)
    data=b"".join(b"\0"+b[y*w*3:(y+1)*w*3] for y in range(h))
    return b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",w,h,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(data,3))+chunk(b"IEND",b"")

class VirtualSession:
    """A reusable explicit session; frames captured from its private local X server."""
    def __init__(self,serial,package,width=720,height=1280,dpi=240,*,sdk_controls=False,local_ime=False):
        if not re.fullmatch(r"[a-zA-Z0-9_.]+",package):raise ValueError("package")
        if not isinstance(serial,str) or not serial:raise ValueError("explicit paired ADB device required")
        self.serial=serial;self.package=package;self.width=int(width);self.height=int(height);self.dpi=int(dpi)
        if min(self.width,self.height,self.dpi)<=0:raise ValueError("geometry")
        self.did=None;self.scrcpy=None;self.xserver=None;self.tmp=None;self.log=None;self.xlog=None
        self.closed=False;self.seq=0;self.diagnostics={};self.sdk_controls=bool(sdk_controls);self.local_ime=bool(local_ime);self.title="POCO-Virtual-"+secrets.token_hex(8)
    def __enter__(self):
        try:self.before=displays(self.serial)
        except (RuntimeError,subprocess.TimeoutExpired):
            ensure_paired_transport(self.serial)
            self.before=displays(self.serial)
        self.host=activities(self.serial).get(0)
        if self.host==self.package:raise RuntimeError("Target is active on physical display; choose distinct app")
        self.tmp=tempfile.TemporaryDirectory(prefix="poco-virtual-")
        folder=Path(self.tmp.name);auth=folder/"Xauthority";auth.touch(mode=0o600)
        self.log=(folder/"scrcpy.log").open("w+");self.xlog=(folder/"xvfb.log").open("w+")
        try:
            # A private cookie and no TCP listener; never use an existing desktop.
            for _ in range(5):
                self.xdisplay=":"+str(100+secrets.randbelow(800))
                subprocess.run(["xauth","-f",str(auth),"add",self.xdisplay,".",secrets.token_hex(16)],check=True,capture_output=True,timeout=5)
                self.xserver=subprocess.Popen(["Xvfb",self.xdisplay,"-screen","0",f"{self.width}x{self.height}x24","-auth",str(auth),"-nolisten","tcp","-noreset"],stdout=self.xlog,stderr=subprocess.STDOUT)
                time.sleep(.45)
                if self.xserver.poll() is None:break
            else:raise RuntimeError("Private X display unavailable")
            self.env=dict(os.environ,DISPLAY=self.xdisplay,XAUTHORITY=str(auth),SDL_VIDEODRIVER="x11")
            self.env.setdefault("SCRCPY_SERVER_PATH",str(FOCUS_SERVER))
            self.scrcpy=subprocess.Popen(["scrcpy","-s",self.serial,f"--new-display={self.width}x{self.height}/{self.dpi}",f"--start-app={self.package}","--no-audio","--keyboard="+("sdk" if self.sdk_controls else "disabled"),"--mouse="+("sdk" if self.sdk_controls else "disabled"),"--window-title="+self.title,"--no-clipboard-autosync","--no-power-on","--no-vd-system-decorations",*(["--display-ime-policy=local"] if self.local_ime else []),"--render-driver=software","--window-borderless","--window-x=0","--window-y=0",f"--window-width={self.width}",f"--window-height={self.height}","--max-fps=15"],env=self.env,stdout=self.log,stderr=subprocess.STDOUT)
            end=time.monotonic()+10
            while time.monotonic()<end:
                if self.scrcpy.poll() is not None:raise RuntimeError("scrcpy ended")
                new=displays(self.serial)-self.before;a=activities(self.serial)
                if len(new)==1:
                    d=next(iter(new))
                    if d!=0 and a.get(d)==self.package and a.get(0)!=self.package:self.did=d;break
                time.sleep(.2)
            if self.did is None:raise RuntimeError("Secondary Activity not observed")
            self.frame(timeout=7)
            return self
        except BaseException:self.close();raise
    def check(self):
        if self.closed or self.did is None or self.did==0 or self.scrcpy.poll() is not None or self.xserver.poll() is not None:raise RuntimeError("Virtual session unavailable")
        if self.did not in displays(self.serial):raise RuntimeError("Virtual display removed")
        a=activities(self.serial)
        if a.get(self.did)!=self.package or a.get(0)==self.package:raise RuntimeError("Target display identity changed")
        return a
    def frame(self,timeout=4):
        end=time.monotonic()+timeout
        while time.monotonic()<end:
            self.check()
            helper=Path(__file__).resolve().with_name("virtual_frame_capture")
            p=None
            if helper.is_file() and os.access(helper,os.X_OK):
                try:
                    fast=subprocess.run([str(helper),self.xdisplay,str(self.width),str(self.height)],env=self.env,capture_output=True,timeout=max(1,end-time.monotonic()))
                    if fast.returncode==0 and len(fast.stdout)==self.width*self.height*3:p=fast
                except (OSError,subprocess.TimeoutExpired):pass
            if p is not None:self.frame_backend="x11_native"
            else:
                self.frame_backend="ffmpeg"
                p=subprocess.run(["ffmpeg","-nostdin","-v","error","-f","x11grab","-draw_mouse","0","-framerate","10","-video_size",f"{self.width}x{self.height}","-i",self.xdisplay+".0","-frames:v","1","-pix_fmt","rgb24","-f","rawvideo","-threads","1","-"],env=self.env,capture_output=True,timeout=max(1,end-time.monotonic()))
            if p.returncode:raise RuntimeError("Virtual framebuffer capture failed: "+p.stderr.decode(errors="replace")[-200:])
            b=p.stdout
            if len(b)==self.width*self.height*3 and max(b[::97])-min(b[::97])>=12:
                self.seq+=1;return self.seq,(self.width,self.height,b)
            time.sleep(.15)
        raise RuntimeError("No nonblank virtual framebuffer")
    def _action(self,source,command,*args):
        self.check();t=time.monotonic()
        adb(self.serial,"shell","input",source,"-d",str(self.did),command,*map(str,args))
        self.check()
        return {"dispatch_ms":round((time.monotonic()-t)*1000),"display":self.did,"outcome_verified":False}
    def tap(self,x,y,source="touchscreen"):
        if source not in ("touchscreen","mouse"):raise ValueError("source")
        if not 0<=x<self.width or not 0<=y<self.height:raise ValueError("coordinate")
        return self._action(source,"tap",int(x),int(y))
    def key(self,key):
        if not re.fullmatch(r"KEYCODE_[A-Z0-9_]+",key):raise ValueError("keycode")
        return self._action("keyboard","keyevent",key)
    def swipe(self,x1,y1,x2,y2,duration=300):
        if not all(0<=x<self.width for x in (x1,x2)) or not all(0<=y<self.height for y in (y1,y2)) or duration<1:raise ValueError("gesture geometry")
        return self._action("touchscreen","swipe",int(x1),int(y1),int(x2),int(y2),int(duration))
    def _xinput(self,*args):
        self.check()
        if not self.sdk_controls:raise RuntimeError("SDK client controls not enabled in this session")
        # Private X server and exact window identity; no desktop-wide target selection.
        w=subprocess.run(["xdotool","getwindowfocus","getwindowname"],env=self.env,capture_output=True,text=True,timeout=3,check=True)
        if w.stdout.strip()!=self.title:raise RuntimeError("scrcpy window not focused in private X server")
        t=time.monotonic()
        subprocess.run(["xdotool",*args],env=self.env,capture_output=True,timeout=8,check=True)
        self.check()
        return {"display":self.did,"dispatch_ms":round((time.monotonic()-t)*1000),"outcome_verified":False}
    def pinch(self,x1,y1,x2,y2):
        if not all(0<=x<self.width for x in (x1,x2)) or not all(0<=y<self.height for y in (y1,y2)):raise ValueError("gesture geometry")
        # scrcpy's documented Ctrl+left-drag generates a symmetric second pointer.
        try:return self._xinput("mousemove",str(int(x1)),str(int(y1)),"keydown","Control_L","mousedown","1","sleep","0.15","mousemove",str(int(x2)),str(int(y2)),"sleep","0.25","mouseup","1","keyup","Control_L")
        except Exception:
            # Release only this private client's synthetic button/modifier.
            try:subprocess.run(["xdotool","mouseup","1","keyup","Control_L"],env=self.env,capture_output=True,timeout=2)
            except Exception:pass
            raise
    def sdk_text(self,text):
        if not isinstance(text,str) or not text or any(not 32<=ord(c)<=126 for c in text):raise ValueError("SDK text supports printable ASCII only; Unicode requires a verified text backend")
        return self._xinput("type","--clearmodifiers","--delay","80","--",text)
    def observe_editor(self,view_id,call=None):
        from ui_agent import invoke
        call=call or invoke
        self.check()
        f=call("observe",{"package":self.package,"display_id":self.did,"include_text":True})
        if f.get("package")!=self.package or f.get("geometry",{}).get("display_id")!=self.did or not f.get("snapshot"):
            raise RuntimeError("Secondary editor identity not verified")
        ns=[n for n in f.get("nodes",[]) if n.get("editable") and n.get("view_id")==view_id]
        if len(ns)!=1:raise RuntimeError("Editor absent or ambiguous")
        return f,ns[0]
    def set_text(self,view_id,expected,text,call=None):
        from ui_agent import invoke
        call=call or invoke
        if not isinstance(expected,str) or not isinstance(text,str):raise ValueError("Text required")
        t=time.monotonic()
        f,n=self.observe_editor(view_id,call)
        current="" if n.get("showing_hint") else n.get("text","")
        if current!=expected:raise RuntimeError("Editor content differs from expected")
        r=call("act",{"package":self.package,"display_id":self.did,"snapshot":f["snapshot"],"node":n["id"],"action":"set_text","effect":"edit","text":text})
        self.check()
        if r.get("display_id")!=self.did or r.get("outcome_verified") is not True:raise RuntimeError("Edit outcome unverified; do not replay")
        return {"display":self.did,"method":r.get("method"),"outcome_verified":True,"elapsed_ms":round((time.monotonic()-t)*1000)}
    def needs_recreation(self):
        if self.closed or self.did is None:return True
        if self.scrcpy.poll() is not None or self.xserver.poll() is not None:return True
        return self.did not in displays(self.serial)
    def recover(self):
        """Explicit recovery, never replay a prior input or claim UI continuity."""
        old=self.did
        self.close()
        replacement=VirtualSession(self.serial,self.package,self.width,self.height,self.dpi,sdk_controls=self.sdk_controls,local_ime=self.local_ime)
        replacement.__enter__()
        return replacement,{"old_display":old,"new_display":replacement.did,"replayed_actions":0,"ui_state_preserved":False}
    def close(self):
        if self.closed:return
        self.closed=True
        for p in (self.scrcpy,self.xserver):
            if p is not None and p.poll() is None:
                p.terminate()
                try:p.wait(timeout=4)
                except subprocess.TimeoutExpired:p.kill();p.wait(timeout=4)
        for name,f in (("scrcpy",self.log),("xvfb",self.xlog)):
            if f is not None:
                f.flush();f.seek(0);self.diagnostics[name]=f.read()[-2000:];f.close()
        if self.tmp:self.tmp.cleanup()
    def __exit__(self,*args):self.close()


def physical_foreground(call=None):
    from ui_agent import invoke
    call=call or invoke
    current=call("ui-current",{"display_id":0})
    package=current.get("package")
    if not isinstance(package,str) or not package:raise RuntimeError("Physical foreground unavailable")
    return package

def choose_backend(serial,package):
    if physical_foreground()==package:
        raise RuntimeError("Target is active on the physical display; use explicit physical mode if intended")
    try:ensure_paired_transport(serial)
    except (OSError,RuntimeError,subprocess.TimeoutExpired):
        import local_virtual_backend as local
        if local.available():return {"backend":"virtual","package":package,"reason":"preserve_physical_foreground","transport":"embedded_local"}
        raise RuntimeError("Neither paired ADB nor embedded shell transport is available; physical workflow remains available")
    return {"backend":"virtual","package":package,"reason":"preserve_physical_foreground"}

class PhysicalSession:
    """Semantic-only route for an already foreground app. Never launches it."""
    def __init__(self,serial,package,call=None):
        self.serial=serial;self.package=package;self.did=0;self.closed=False
        self.call=call
    def __enter__(self):self.check();return self
    def check(self):
        if self.closed or physical_foreground(self.call)!=self.package:raise RuntimeError("Physical target changed; reobserve")
        return {0:self.package}
    def observe_editor(self,view_id,call=None):
        from ui_agent import invoke
        call=call or invoke;self.check()
        f=call("observe",{"package":self.package,"display_id":0,"include_text":True})
        if f.get("package")!=self.package or f.get("geometry",{}).get("display_id")!=0 or not f.get("snapshot"):
            raise RuntimeError("Physical editor identity not verified")
        ns=[n for n in f.get("nodes",[]) if n.get("editable") and n.get("view_id")==view_id]
        if len(ns)!=1:raise RuntimeError("Editor absent or ambiguous")
        return f,ns[0]
    def set_text(self,view_id,expected,text,call=None):
        from ui_agent import invoke
        call=call or invoke;t=time.monotonic()
        f,n=self.observe_editor(view_id,call)
        current="" if n.get("showing_hint") else n.get("text","")
        if current!=expected:raise RuntimeError("Editor content differs from expected")
        call("act",{"package":self.package,"display_id":0,"snapshot":f["snapshot"],"node":n["id"],"action":"set_text","effect":"edit","text":text})
        f2,n2=self.observe_editor(view_id,call)
        if ("" if n2.get("showing_hint") else n2.get("text",""))!=text:raise RuntimeError("Edit outcome unverified; do not replay")
        return {"display":0,"method":"physical_accessibility","outcome_verified":True,"elapsed_ms":round((time.monotonic()-t)*1000)}
    def close(self):self.closed=True


def ensure_paired_transport(serial):
    """Reconnect the explicitly selected, already paired TCP endpoint only."""
    try:
        if adb(serial,"get-state",timeout=3).strip()=="device":return False
    except (RuntimeError,subprocess.TimeoutExpired):pass
    if not re.fullmatch(r"(?:[0-9]{1,3}\.){3}[0-9]{1,3}:[0-9]+",serial):
        raise RuntimeError("Selected transport unavailable")
    p=subprocess.run(["adb","connect",serial],stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=8)
    if p.returncode or adb(serial,"get-state",timeout=4).strip()!="device":
        raise RuntimeError("Paired transport not restored")
    return True

def preflight_recovery(session):
    if getattr(session,"transport",None)=="embedded_local":
        if not session.needs_recreation():return session,None
        return session.recover()
    reconnected=ensure_paired_transport(session.serial)
    if not reconnected and not session.needs_recreation():return session,None
    replacement,receipt=session.recover()
    receipt["transport_reconnected"]=reconnected
    return replacement,receipt
