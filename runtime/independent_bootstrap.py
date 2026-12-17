"""Independent UI bootstrap over the existing paired ADB transport.
Never supplies credentials or changes Android permissions. Uses only the app's
normal Start Server dialog, with its already configured masked credential.
"""
import argparse, json, pathlib, re, struct, subprocess, sys, time
BASE=pathlib.Path(__file__).resolve().parent
REF=BASE/"bootstrap-reference"
PKG="com.mobilemcp.pro"
W,H=528,1148
# Reference crops contain non-sensitive labels only, not the credential field.
CROPS={
    "main_title":(25,124,270,166),
    "main_stopped":(54,299,208,333),
    "main_button":(190,821,338,863),
    "dialog_title":(62,520,390,556),
    "dialog_start":(405,645,466,675),
}
def cmd(args,timeout=12,binary=False,input=None):
    return subprocess.check_output(args,timeout=timeout,text=not binary,input=input)
def adb(s,*args):return cmd(["adb","-s",s,*args])
def normalize(raw):
    return cmd(["ffmpeg","-nostdin","-v","error","-f","png_pipe","-i","pipe:0","-vf",f"scale={W}:{H}:flags=area","-frames:v","1","-f","rawvideo","-pix_fmt","rgb24","pipe:1"],binary=True,input=raw)
def crop(raw,rect):
    x1,y1,x2,y2=rect
    return b"".join(raw[(y*W+x1)*3:(y*W+x2)*3] for y in range(y1,y2))
def capture(s):
    raw=cmd(["adb","-s",s,"exec-out","screencap","-p"],binary=True)
    if raw[:8]!=b"\x89PNG\r\n\x1a\n":raise RuntimeError("Screenshot unavailable")
    w,h=struct.unpack(">II",raw[16:24])
    return normalize(raw),(w,h)
def score(frame,label):
    reference=REF/(label+".rgb")
    if not reference.is_file():return 255
    a=crop(frame,CROPS[label]);b=reference.read_bytes()
    return sum(abs(x-y) for x,y in zip(a,b))/len(a) if len(a)==len(b) and a else 255
def classify(frame):
    scores={n:round(score(frame,n),2) for n in CROPS}
    if max(scores[n] for n in ("main_title","main_stopped","main_button"))<7:
        return "STOPPED_SCREEN",scores
    if max(scores[n] for n in ("dialog_title","dialog_start"))<7:
        return "START_DIALOG",scores
    return "UNKNOWN",scores
def server_button(rgb,action="Start"):
    # Re-evaluate the actual viewport. No fixed hit box across app versions.
    import native_vision,virtual_backend
    words=native_vision.ocr(virtual_backend.png(rgb),"eng",include_line=True)["words"]
    candidates=[]
    for left,right in zip(words,words[1:]):
        if (left["text"],right["text"])!=(action,"Server") or left["line"]!=right["line"]:continue
        a,b=left["bounds"],right["bounds"]
        candidates.append(((a[0]+b[2])//2,(a[1]+b[3])//2))
    if len(candidates)==1:return candidates[0]
    return None

def state(s):
    raw=adb(s,"shell",'dumpsys window | grep mCurrentFocus; dumpsys window policy | grep -E "showing=|mIsShowing="; dumpsys power | grep mWakefulness=')
    m=re.search(r"mCurrentFocus=Window\{([^ ]+) u\d+ ([^}]+)\}",raw)
    return {"awake": "mWakefulness=Awake" in raw, "unlocked":"showing=false" in raw and "showing=true" not in raw,"focus":m.group(2) if m else None,"window":m.group(1) if m else None}
def ping():
    r=subprocess.run(["node",str(BASE/"droidpilot.cjs"),"ping"],capture_output=True,text=True,timeout=8)
    if r.returncode:return False
    try:return json.loads(r.stdout).get("data",{}).get("pong") is True
    except ValueError:return False
def require_foreground(s):
    v=state(s)
    if not v["unlocked"] or not v["awake"]:raise RuntimeError("Android locked or asleep; unlock normally")
    if v["focus"]!=PKG+"/"+PKG+".MainActivity":raise RuntimeError("DroidPilot foreground not verified")
    return v
def tap(s,shape,x,y,expected):
    if require_foreground(s)!=expected:raise RuntimeError("Foreground changed before input")
    w,h=shape
    adb(s,"shell","input","touchscreen","-d","0","tap",str(round(x*w/W)),str(round(y*h/H)))
def run(s):
    start=time.monotonic()
    if ping():return {"status":"ALREADY_RUNNING","ping":True}
    if adb(s,"get-state").strip()!="device":raise RuntimeError("Paired ADB unavailable")
    v=state(s)
    if not v["unlocked"] or not v["awake"]:raise RuntimeError("Android locked or asleep; unlock normally")
    if v["focus"]!=PKG+"/"+PKG+".MainActivity":
        adb(s,"shell","am","start","-n",PKG+"/.MainActivity")
        time.sleep(.6)
    v=require_foreground(s);frame,shape=capture(s);kind,scores=classify(frame)
    steps=[]
    if kind!="START_DIALOG":
        button=(264,842) if kind=="STOPPED_SCREEN" else server_button((W,H,frame))
        if button is None:raise RuntimeError("Start Server control not located")
        tap(s,shape,*button,v);steps.append("start_button")
        end=time.monotonic()+8
        while time.monotonic()<end:
            if ping():return {"status":"PASS","ping":True,"steps":steps,"elapsed_ms":round((time.monotonic()-start)*1000)}
            v=require_foreground(s);frame,shape=capture(s);kind,scores=classify(frame)
            if kind=="START_DIALOG":break
            time.sleep(.2)
    if kind!="START_DIALOG":raise RuntimeError("Startup unverified. Check the local authentication dialog.")
    tap(s,shape,434,659,v);steps.append("configured_token_start")
    end=time.monotonic()+8
    while time.monotonic()<end:
        if ping():
            return {"status":"PASS","ping":True,"steps":steps,"elapsed_ms":round((time.monotonic()-start)*1000)}
        time.sleep(.25)
    raise RuntimeError("Start requested; ping not confirmed, no replay")
def main():
    p=argparse.ArgumentParser();p.add_argument("serial");a=p.parse_args()
    print(json.dumps(run(a.serial)))
if __name__=="__main__":main()

