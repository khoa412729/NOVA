"""Normal DroidPilot Start Server UI on a supported Android secondary display."""
import pathlib,subprocess,time,re
import virtual_backend as v
import independent_bootstrap as boot
BASE=pathlib.Path(__file__).resolve().parent
def power(s):
 raw=v.adb(s,'shell','dumpsys window policy | grep -E "showing=|mIsShowing="; dumpsys power | grep -E "mWakefulness=|mLastWakeTime=|mLastSleepTime="; dumpsys display | grep -E "mDisplayId=|mScreenState="')
 d=None;states={}
 for line in raw.splitlines():
  m=re.search(r'mDisplayId=(\d+)',line)
  if m:d=int(m[1])
  m=re.search(r'mScreenState=(\w+)',line)
  if m and d is not None:states[d]=m[1]
 return {'locked':'showing=true' in raw,'non_awake':bool(re.search(r'mWakefulness=(Dozing|Asleep)',raw)),'wake':re.search(r'mLastWakeTime=(\d+)',raw)[1],'sleep':re.search(r'mLastSleepTime=(\d+)',raw)[1],'screens':states}
def crop(im,rect):
 w,h,data=im;x1,y1,x2,y2=rect
 return x2-x1,y2-y1,b''.join(data[(y*w+x1)*3:(y*w+x2)*3] for y in range(y1,y2))
def ocr(im,rect,psm='6'):
 return subprocess.run(['tesseract','stdin','stdout','--tessdata-dir',str(BASE/'native-tessdata'),'-l','eng','--psm',psm],input=v.png(crop(im,rect)),capture_output=True,timeout=6,check=True).stdout.decode().strip()
def run(s):
 if boot.ping():return {'status':'ALREADY_RUNNING','ping':True}
 initial=power(s)
 def check():
  now=power(s)
  if not(now['locked'] and now['non_awake'] and now['wake']==initial['wake'] and now['sleep']==initial['sleep'] and now['screens'].get(0)=='OFF'):
   raise RuntimeError('Physical display state changed; reobserve')
  return now
 check();t=time.monotonic()
 with v.VirtualSession(s,'com.mobilemcp.pro') as z:
  im=z.frame()[1]
  button=boot.server_button(im)
  if button:
   check();z.tap(*button)
   end=time.monotonic()+8
   while time.monotonic()<end:
    check()
    if boot.ping():break
    im=z.frame()[1]
    if 'Local pilot authentication' in ocr(im,(40,480,680,600)):break
    time.sleep(.2)
  # Observe only the title and action label, not the credential field.
  if not boot.ping():
   if 'Local pilot authentication' not in ocr(im,(40,480,680,600)) or 'Start' not in ocr(im,(560,675,640,723),'7'):
    raise RuntimeError('Start dialog layout differs; fresh visual observation required')
   check();z.tap(602,699)
  end=time.monotonic()+8
  while time.monotonic()<end:
   check()
   if boot.ping():break
   time.sleep(.25)
  else:raise RuntimeError('Start requested; ping not confirmed')
  result={'status':'PASS','ping':True,'display':z.did,'elapsed_ms':round((time.monotonic()-t)*1000)}
 check();result['physical_lock_preserved']=True;result['remaining_displays']=sorted(v.displays(s))
 return result
