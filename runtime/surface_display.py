"""Native pixel capture/input for an explicitly selected, existing virtual display.
Uses POCO's authenticated embedded shell; does not access the physical lock screen."""
import fcntl, ctypes as C, subprocess, re, shlex, time, json, hashlib
from pathlib import Path
from contextlib import contextmanager, ExitStack
import selectors
from local_virtual_backend import TERMINAL, shell, parse_activities, ACTIVITY_QUERY
from local_vision import image_dimensions

class PNG(C.Structure):
    _fields_=[("opaque",C.c_void_p)]+[(k,C.c_uint32) for k in ("version","width","height","format","flags","colormap_entries","warning_or_error")]+[("message",C.c_char*64)]

def png_to_jpeg(data,quality=95):
    lib=C.CDLL("libpng16.so.16")
    lib.png_image_begin_read_from_memory.argtypes=[C.POINTER(PNG),C.c_void_p,C.c_size_t]
    lib.png_image_finish_read.argtypes=[C.POINTER(PNG),C.c_void_p,C.c_void_p,C.c_int32,C.c_void_p]
    lib.png_image_free.argtypes=[C.POINTER(PNG)]
    p=PNG();p.version=1
    if not lib.png_image_begin_read_from_memory(C.byref(p),data,len(data)):raise ValueError("Invalid PNG")
    try:
        p.format=2;w,h=p.width,p.height;buf=C.create_string_buffer(w*h*3)
        if not lib.png_image_finish_read(C.byref(p),None,buf,0,None):raise ValueError("PNG decode failed")
    finally:lib.png_image_free(C.byref(p))
    j=C.CDLL("libturbojpeg.so.0");j.tjInitCompress.restype=C.c_void_p
    j.tjCompress2.argtypes=[C.c_void_p,C.c_void_p,C.c_int,C.c_int,C.c_int,C.c_int,C.POINTER(C.c_void_p),C.POINTER(C.c_ulong),C.c_int,C.c_int,C.c_int]
    j.tjFree.argtypes=[C.c_void_p];j.tjDestroy.argtypes=[C.c_void_p]
    c=j.tjInitCompress();o=C.c_void_p();n=C.c_ulong()
    try:
        if j.tjCompress2(c,buf,w,w*3,h,0,C.byref(o),C.byref(n),2,quality,0):raise RuntimeError("JPEG encode failed")
        return C.string_at(o,n.value)
    finally:
        if o:j.tjFree(o)
        j.tjDestroy(c)

class SurfaceDisplay:
    def __init__(self,display_id,surface_id,package):
        self.did=int(display_id);self.sid=int(surface_id);self.package=package
        if self.did<=0 or self.sid<=0:raise ValueError("Select an isolated display")
        self.geometry=None
    def check(self):
        raw=shell(ACTIVITY_QUERY+"; echo SURFACES; dumpsys SurfaceFlinger --display-id; echo GEOMETRY; wm size -d "+str(self.did),read_only=True)
        activity,rest=raw.split("\nSURFACES\n",1);surfaces,geo=rest.split("\nGEOMETRY\n",1)
        if parse_activities(activity).get(self.did)!=self.package:raise RuntimeError("Target not on selected display")
        if not re.search(r"^Display "+str(self.sid)+r" \(Virtual display\):",surfaces,re.M):raise RuntimeError("Selected virtual surface unavailable")
        m=re.findall(r"(?:Physical|Override) size: (\d+)x(\d+)",geo)
        if not m:raise RuntimeError("Display geometry unavailable")
        self.geometry=tuple(map(int,m[-1]));return self.geometry
    def capture(self):
        geometry=self.check()
        p=subprocess.run([*TERMINAL,"-c","screencap -d "+str(self.sid)+" -p"],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25)
        if p.returncode:raise RuntimeError("Surface capture failed: "+p.stderr.decode(errors="replace")[-250:])
        if image_dimensions(p.stdout)!=geometry:raise RuntimeError("Surface geometry changed")
        self.check()
        return p.stdout
    def jpeg(self):return png_to_jpeg(self.capture())
    def tap(self,x,y):
        w,h=self.check();x=int(x);y=int(y)
        if not (0<=x<w and 0<=y<h):raise ValueError("Point outside display")
        return shell(f"input touchscreen -d {self.did} tap {x} {y}")
    def swipe(self,x,y,ex,ey,duration=500):
        w,h=self.check();x,y,ex,ey=map(int,(x,y,ex,ey))
        if not (0<=x<w and 0<=ex<w and 0<=y<h and 0<=ey<h):raise ValueError("Points outside display")
        return shell(f"input touchscreen -d {self.did} swipe {x} {y} {ex} {ey} {int(duration)}")
    def save(self,path):
        p=Path(path);data=self.capture();p.parent.mkdir(parents=True,exist_ok=True)
        if p.suffix.lower() in (".jpg",".jpeg"):data=png_to_jpeg(data)
        p.write_bytes(data)
        return {"file":str(p),"display_id":self.did,"dimensions":image_dimensions(data),"sha256":hashlib.sha256(data).hexdigest(),"bytes":len(data)}


def virtual_surfaces(raw):
    return {int(s) for s in re.findall(r"^Display (\d+) \(Virtual display\):",raw,re.M)}

@contextmanager
def secondary_display(transport, apk, geometry, before, timeout=25):
    """Keep the installed secondary-display helper alive for the caller's scope.

    The normal route is the embedded terminal. During an APK replacement the
    paired ADB shell owns the helper so its stdin survives the app restart.
    """
    if not apk.startswith("/data/app/") or not re.fullmatch(r"[1-9]\d*x[1-9]\d*/[1-9]\d*", geometry):
        raise ValueError("Missing installed APK or display geometry")
    q = shlex.quote(apk)
    command = f"CLASSPATH={q} app_process /system/bin com.mobilemcp.pro.shell.SecondaryDisplayMain {q} {geometry}"
    with subprocess.Popen([*transport, command], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          stderr=subprocess.DEVNULL, text=True) as proc:
        try:
            with selectors.DefaultSelector() as sel:
                sel.register(proc.stdout, selectors.EVENT_READ)
                if not sel.select(timeout):
                    raise RuntimeError("Display startup timed out")
                match = re.fullmatch(r"DISPLAY_ID=([1-9]\d*)", proc.stdout.readline().strip())
            if not match or int(match[1]) in before:
                raise RuntimeError("New display identity unavailable")
            yield int(match[1])
        finally:
            proc.stdin.close()
            try:
                proc.wait(timeout=8)
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


class ManagedSurfaceSession:
    """Own the existing SecondaryDisplayMain for exactly the caller's lifetime."""
    def __init__(self,package,width=2756,height=1268,dpi=520):
        self.package=package;self.width=int(width);self.height=int(height);self.dpi=int(dpi);self.scope=ExitStack()
    def __enter__(self):
        with open(Path(__file__).resolve().parent/"surface-startup.lock","a") as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            return self._start()
    def _start(self):
        from local_virtual_backend import startup_context
        before,activities,component=startup_context(self.package)
        if activities.get(0)==self.package:raise RuntimeError("Target active on physical display")
        surfaces=virtual_surfaces(shell("dumpsys SurfaceFlinger --display-id",read_only=True))
        apk=shell("pm path com.mobilemcp.pro | head -1",read_only=True).removeprefix("package:")
        try:
            geometry=f"{self.width}x{self.height}/{self.dpi}"
            did=self.scope.enter_context(secondary_display([*TERMINAL,"-c"],apk,geometry,before))
            new=virtual_surfaces(shell("dumpsys SurfaceFlinger --display-id",read_only=True))-surfaces
            if len(new)!=1:raise RuntimeError("Cannot associate new virtual surface")
            sid=new.pop()
            shell("am start -W --display "+str(did)+" -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n "+shlex.quote(component))
            d=SurfaceDisplay(did,sid,self.package)
            until=time.monotonic()+15
            while time.monotonic()<until:
                try:
                    if d.check()==(self.width,self.height):self.display=d;return d
                except RuntimeError:pass
                time.sleep(.3)
            raise RuntimeError("Target display geometry unavailable")
        except BaseException:self.close();raise
    def close(self):
        self.scope.close()
    def __exit__(self,*args):self.close()

def main():
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("display_id",type=int);p.add_argument("surface_id",type=int);p.add_argument("package")
    sub=p.add_subparsers(dest="op",required=True)
    s=sub.add_parser("capture");s.add_argument("path")
    s=sub.add_parser("tap");s.add_argument("x",type=int);s.add_argument("y",type=int)
    s=sub.add_parser("swipe");s.add_argument("x",type=int);s.add_argument("y",type=int);s.add_argument("ex",type=int);s.add_argument("ey",type=int)
    a=p.parse_args();d=SurfaceDisplay(a.display_id,a.surface_id,a.package)
    print(json.dumps(d.save(a.path) if a.op=="capture" else d.tap(a.x,a.y) if a.op=="tap" else d.swipe(a.x,a.y,a.ex,a.ey),ensure_ascii=False))
if __name__=="__main__":main()
