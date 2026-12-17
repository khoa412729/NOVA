"""Local virtual display using DroidPilot Embedded Shell and official scrcpy.
Only video travels via an authenticated, single-use localhost connection.
No network listener for input, no ADB emulation, no shared user-screen files.
"""
import struct, os, re, shlex, subprocess, socket, secrets, tempfile, threading, time, hashlib, shutil
from pathlib import Path
import virtual_backend as vb
BASE=Path(__file__).resolve().parent
TERMINAL=['node',str(BASE/'droidpilot-terminal.cjs')]
SERVER=Path(os.environ.get('SCRCPY_SERVER_PATH',str(vb.FOCUS_SERVER)))
HELPER=BASE/'local-video-control.jar'

def _shell_once(command,timeout=12):
    p=subprocess.run([*TERMINAL,'-c',command],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,timeout=timeout)
    if p.returncode:raise RuntimeError('Local shell command failed: '+(p.stderr or p.stdout)[-1600:])
    return p.stdout.strip()

def shell(command,timeout=12,*,read_only=False):
    # Only observations may be retried. Never replay a launch, input or mutation.
    attempts=3 if read_only else 1
    for i in range(attempts):
        try:return _shell_once(command,timeout)
        except (RuntimeError,subprocess.TimeoutExpired,OSError):
            if i+1==attempts:raise
            time.sleep(.3*(i+1))
def available():
    try:return shell('id -u',read_only=True)=='2000'
    except (OSError,RuntimeError,subprocess.TimeoutExpired):return False
def displays():return {int(x) for x in shell('cmd display get-displays -i',read_only=True).splitlines() if x.isdigit()}
def parse_activities(raw):
    a={};d=None
    for line in raw.splitlines():
        m=re.search(r"Display #(\d+)",line)
        if m:d=int(m[1])
        if d is not None and "topResumedActivity=" in line:
            m=re.search(r"\bu\d+ ([\w.]+)/",line)
            if m:a[d]=m[1]
    return a
ACTIVITY_QUERY="dumpsys activity activities | grep -E '^Display #|topResumedActivity='"
def activities():
    return parse_activities(shell(ACTIVITY_QUERY,read_only=True))
def startup_context(package):
    raw=shell("id -u; echo DISPLAY_IDS; cmd display get-displays -i; echo ACTIVITIES; "+ACTIVITY_QUERY+
              "; echo COMPONENT; cmd package resolve-activity --brief -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -p "+shlex.quote(package),read_only=True)
    uid,rest=raw.split("\nDISPLAY_IDS\n",1)
    ids,rest=rest.split("\nACTIVITIES\n",1)
    acts,resolved=rest.split("\nCOMPONENT\n",1)
    if uid.strip()!="2000":raise RuntimeError("Embedded shell identity unavailable")
    components=[x for x in resolved.splitlines() if re.fullmatch(re.escape(package)+r"/[A-Za-z0-9_.$]+",x)]
    if len(components)!=1:raise RuntimeError("Launcher component not resolved")
    return {int(x) for x in ids.splitlines() if x.isdigit()},parse_activities(acts),components[0]

class LocalVirtualSession(vb.VirtualSession):
    def __init__(self,serial,package,width=720,height=1280,dpi=240,*,sdk_controls=False,local_ime=False):
        super().__init__(serial,package,width,height,dpi,sdk_controls=False,local_ime=False)
        self.transport='embedded_local';self.remote=None;self.scid=None;self.worker=None;self.decoder=None;self.conn=None;self.listener=None;self.cv=threading.Condition();self.latest=None;self.generation=0;self.last_action_generation=0;self.frame_backend='local_h264';self.staging=[];self.threads=[]
    def __enter__(self):
        self.before,initial,component=startup_context(self.package);self.host=initial.get(0)
        if self.host==self.package:raise RuntimeError('Target already active on physical display')
        self.tmp=tempfile.TemporaryDirectory(prefix='poco-local-virtual-')
        tag=secrets.token_hex(10);self.remote='/data/local/tmp/poco-local-'+tag;scid=secrets.token_hex(4)
        # scrcpy uses a signed-positive scid.
        scid='0'+scid[1:];self.scid=scid
        token=secrets.token_hex(32)
        try:
            self.listener=socket.socket(socket.AF_INET,socket.SOCK_STREAM)
            self.listener.bind(('127.0.0.1',0));self.listener.listen(1);self.listener.settimeout(12)
            port=self.listener.getsockname()[1]
            for name,source in [('server',SERVER),('helper',HELPER)]:
                dest=Path('/sdcard/Download')/('poco-local-'+tag+'-'+name+'.jar')
                shutil.copyfile(source,dest);self.staging.append(dest)
            a,b=map(str,self.staging)
            out=shell(f'umask 077; mkdir {self.remote} && cp {a} {self.remote}/server.jar && cp {b} {self.remote}/helper.jar && chmod 444 {self.remote}/*.jar && sha256sum {self.remote}/*.jar')
            if not all(hashlib.sha256(p.read_bytes()).hexdigest() in out for p in (SERVER,HELPER)):raise RuntimeError('Staged binary integrity mismatch')
            for p in self.staging:p.unlink()
            self.staging=[]
            script=f'''
cd {self.remote} || exit 2
umask 077
CLASSPATH=$PWD/server.jar app_process / com.genymobile.scrcpy.Server 5.1 scid={scid} log_level=info tunnel_forward=true audio=false control=true raw_stream=true new_display={self.width}x{self.height}/{self.dpi} max_fps=15 video_bit_rate=2000000 clipboard_autosync=false power_on=false vd_system_decorations=false cleanup=false > server.log 2>&1 &
sp=$!
echo "$sp" > server.pid
trap 'kill "$sp" 2>/dev/null; wait "$sp" 2>/dev/null; rm -f server.jar helper.jar server.log server.pid helper.pid; cd /; rmdir {self.remote}' EXIT
CLASSPATH=$PWD/helper.jar app_process / LocalVideoStream scrcpy_{scid} {port} {token} &
hp=$!
echo "$hp" > helper.pid
wait "$hp"
'''
            self.worker=subprocess.Popen([*TERMINAL,'-c',script],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            self.conn,_=self.listener.accept();self.conn.settimeout(4)
            auth=b''
            while len(auth)<64:
                b=self.conn.recv(64-len(auth))
                if not b:raise RuntimeError('Video peer closed')
                auth+=b
            if not secrets.compare_digest(auth,token.encode()):raise RuntimeError('Video peer authentication failed')
            self.listener.close();self.listener=None;self.conn.settimeout(None)
            self.decoder=subprocess.Popen(['ffmpeg','-nostdin','-v','error','-probesize','32','-analyzeduration','0','-flags','low_delay','-threads','1','-f','h264','-i','pipe:0','-an','-f','rawvideo','-pix_fmt','rgb24','-threads','1','pipe:1'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,bufsize=0)
            def pump():
                try:
                    while True:
                        b=self.conn.recv(65536)
                        if not b:break
                        view=memoryview(b)
                        while view:
                            n=self.decoder.stdin.write(view)
                            if not n:raise OSError("decoder pipe closed")
                            view=view[n:]
                except (OSError,ValueError,AttributeError):pass
                finally:
                    try:self.decoder.stdin.close()
                    except Exception:pass
            def reader():
                n=self.width*self.height*3
                try:
                    while True:
                        b=bytearray()
                        while len(b)<n:
                            part=self.decoder.stdout.read(n-len(b))
                            if not part:return
                            b.extend(part)
                        with self.cv:self.latest=bytes(b);self.generation+=1;self.cv.notify_all()
                except (OSError,ValueError):pass
            self.threads=[threading.Thread(target=f,daemon=True) for f in (pump,reader)]
            for t in self.threads:t.start()
            # Bind display identity to this server's own creation log, not another concurrent session.
            end=time.monotonic()+12
            while time.monotonic()<end:
                if self.worker.poll() is not None:raise RuntimeError('Local video worker ended')
                raw=shell(f'cat {self.remote}/server.log; echo DISPLAY_IDS; cmd display get-displays -i',read_only=True)
                log,ids=raw.split("DISPLAY_IDS",1)
                m=re.search(r'New display:.*\(id=(\d+)\)',log)
                if m:
                    d=int(m[1])
                    if d>0 and d not in self.before and d in {int(x) for x in ids.splitlines() if x.isdigit()}:self.did=d;break
                time.sleep(.15)
            if self.did is None:raise RuntimeError('Local display identity unavailable')
            with self.cv:self.last_action_generation=self.generation
            shell(f'am start --display {self.did} -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n {shlex.quote(component)}')
            end=time.monotonic()+8
            while time.monotonic()<end:
                a=activities()
                if a.get(self.did)==self.package and a.get(0)!=self.package:break
                time.sleep(.2)
            else:raise RuntimeError('Secondary Activity not observed')
            self.frame(timeout=10)
            return self
        except BaseException:self.close();raise
    def check(self):
        if self.closed or self.did is None or self.worker is None or self.worker.poll() is not None or self.decoder is None or self.decoder.poll() is not None:raise RuntimeError('Local virtual session unavailable')
        a=activities()
        if a.get(self.did)!=self.package or a.get(0)==self.package:raise RuntimeError('Local display target changed')
        return a
    def frame(self,timeout=5):
        self.check()
        with self.cv:
            ok=self.cv.wait_for(lambda:self.latest is not None and self.generation>self.last_action_generation,timeout=timeout)
            if not ok:raise RuntimeError('No fresh local frame after last action')
            self.seq+=1
            return self.seq,(self.width,self.height,self.latest)
    def _action(self,source,command,*args):
        if self.closed or self.did is None or self.did<=0 or self.worker.poll() is not None or self.decoder.poll() is not None:raise RuntimeError("Local virtual session unavailable")
        t=time.monotonic()
        with self.cv:self.last_action_generation=self.generation
        # One embedded shell roundtrip for pre/post display identity and dispatch.
        check=(
            "dumpsys activity activities | awk -v d="+str(self.did)+" -v pkg="+shlex.quote(self.package)+
            " '/^Display #/{display=$2} /topResumedActivity=/{if(display==\"#\"d && index($0,pkg\"/\"))ok=1; if(display==\"#0\" && index($0,pkg\"/\"))host=1} END{exit !(ok && !host)}'"
        )
        # During an Activity transition topResumedActivity may temporarily be absent.
        # Reobserve only, never dispatch the same input twice.
        result=shell(check+" && echo TARGET_BEFORE_OK && input "+shlex.join([source,"-d",str(self.did),command,*map(str,args)])+" && echo INPUT_DISPATCHED")
        if "INPUT_DISPATCHED" not in result:raise RuntimeError("Input delivery uncertain; reobserve")
        for i in range(4):
            try:self.check();break
            except RuntimeError:
                if i==3:raise RuntimeError("Input dispatched; target changed or unavailable; reobserve, do not replay")
                time.sleep(.2)
        return {"display":self.did,"dispatch_ms":round((time.monotonic()-t)*1000),"outcome_verified":False}
    def _touch_packet(self,action,pointer,x,y):
        if not 0<=x<self.width or not 0<=y<self.height:raise ValueError("coordinate")
        return struct.pack(">BBQiiHHHII",2,action,pointer,int(x),int(y),self.width,self.height,0 if action==1 else 65535,0,0)
    def _touch_sequence(self,events):
        packets=[(self._touch_packet(a,p,x,y),delay) for a,p,x,y,delay in events]
        self.check();t=time.monotonic()
        with self.cv:self.last_action_generation=self.generation
        try:
            for packet,delay in packets:
                self.conn.sendall(packet)
                if delay:time.sleep(delay)
        except OSError:
            self.close();raise RuntimeError("Touch delivery uncertain; session closed")
        return {"display":self.did,"dispatch_ms":round((time.monotonic()-t)*1000),"outcome_verified":False,"method":"scrcpy_touch"}
    def tap(self,x,y,source="touchscreen"):
        if source!="touchscreen":return super().tap(x,y,source)
        return self._touch_sequence([(0,0,x,y,.05),(1,0,x,y,0)])
    def direct_swipe(self,x1,y1,x2,y2,duration=300):
        if duration<1:raise ValueError("duration")
        n=max(2,min(60,int(duration/16)))
        events=[(0,0,x1,y1,0)]
        for i in range(1,n+1):events.append((2,0,x1+(x2-x1)*i/n,y1+(y2-y1)*i/n,duration/n/1000))
        events.append((1,0,x2,y2,0))
        return self._touch_sequence(events)
    def swipe(self,x1,y1,x2,y2,duration=300):
        return super().swipe(x1,y1,x2,y2,duration)
    def pinch(self,x1,y1,x2,y2):
        w,h=self.width-1,self.height-1
        events=[(0,0,x1,y1,.03),(0,1,w-x1,h-y1,.06)]
        for i in range(1,13):
            x=x1+(x2-x1)*i/12;y=y1+(y2-y1)*i/12
            events.extend([(2,0,x,y,0),(2,1,w-x,h-y,.025)])
        events.extend([(1,1,w-x2,h-y2,.03),(1,0,x2,y2,0)])
        return self._touch_sequence(events)
    def sdk_text(self,text):
        if not isinstance(text,str) or not text or any(not 32<=ord(c)<=126 for c in text):raise ValueError("Use semantic set_text for Unicode")
        # Android input text encodes spaces with %s. Literal %s cannot be represented safely here.
        if "%s" in text:raise ValueError("Use semantic set_text for literal %s")
        return self._action("keyboard","text",text.replace(" ","%s"))
    def set_text(self,view_id,expected,text,call=None):
        with self.cv:self.last_action_generation=self.generation
        return super().set_text(view_id,expected,text,call)
    def needs_recreation(self):
        return self.closed or self.did is None or self.worker is None or self.worker.poll() is not None or self.decoder is None or self.decoder.poll() is not None or any(not t.is_alive() for t in self.threads)
    def recover(self):
        old=self.did;self.close()
        # Recovery cannot safely proceed while the old owned display persists.
        if old is not None:
            for _ in range(4):
                if old not in displays():break
                time.sleep(.4)
            else:raise RuntimeError("Previous owned display still present")
        r=LocalVirtualSession(self.serial,self.package,self.width,self.height,self.dpi)
        r.__enter__();return r,{'old_display':old,'new_display':r.did,'replayed_actions':0,'ui_state_preserved':False,'transport':'embedded_local'}
    def close(self):
        if self.closed:return
        self.closed=True
        for sock in (self.conn,self.listener):
            if sock:
                try:sock.shutdown(socket.SHUT_RDWR)
                except OSError:pass
                sock.close()
        if self.decoder is not None and self.decoder.poll() is None:
            self.decoder.terminate()
            try:self.decoder.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.decoder.kill();self.decoder.wait(timeout=3)
        if self.worker is not None:
            try:self.worker.wait(timeout=3)
            except subprocess.TimeoutExpired:
                if self.remote and self.scid:
                    try:
                        shell(f'cd {self.remote} 2>/dev/null || exit 0; for name in helper server; do [ -f "$name.pid" ] || continue; pid=$(cat "$name.pid"); case "$pid" in ""|*[!0-9]*) continue;; esac; if [ "$name" = helper ]; then match="LocalVideoStream scrcpy_{self.scid}"; else match="com.genymobile.scrcpy.Server 5.1 scid={self.scid}"; fi; if tr "\\000" " " </proc/$pid/cmdline 2>/dev/null | grep -Fq "$match"; then kill "$pid" 2>/dev/null; fi; done; exit 0')
                    except Exception as e:self.diagnostics["cleanup"]=str(e)
                try:self.worker.wait(timeout=4)
                except subprocess.TimeoutExpired:self.worker.terminate()
        elif self.remote:
            try:shell(f'if [ -d {self.remote} ]; then rm -f {self.remote}/server.jar {self.remote}/helper.jar; rmdir {self.remote}; fi')
            except Exception as e:self.diagnostics["cleanup"]=str(e)
        for p in self.staging:
            try:p.unlink()
            except FileNotFoundError:pass
        for t in self.threads:t.join(timeout=.3)
        if self.tmp:self.tmp.cleanup()
