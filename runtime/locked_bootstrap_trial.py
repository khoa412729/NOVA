import virtual_backend as v, independent_bootstrap as boot, native_bridge as b
import pathlib,subprocess,time,re,json,uuid
import os
s=os.environ['ANDROID_SERIAL']; pkg='com.mobilemcp.pro'
def power():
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
 assert 0<=x1<x2<=w and 0<=y1<y2<=h
 return (x2-x1,y2-y1,b''.join(data[(y*w+x1)*3:(y*w+x2)*3] for y in range(y1,y2)))
def ocr(im,rect,psm='7'):
 raw=v.png(crop(im,rect))
 p=subprocess.run(['tesseract','stdin','stdout','--tessdata-dir',str(pathlib.Path.cwd()/'native-tessdata'),'-l','eng','--psm',psm],input=raw,capture_output=True,timeout=5,check=True)
 return p.stdout.decode().strip()
def same_lock(q):
 return q['locked'] and q['non_awake'] and q['wake']==initial['wake'] and q['sleep']==initial['sleep'] and q['screens'].get(0)=='OFF'
def frame(z):
 assert same_lock(power()),'Physical power/keyguard state changed'
 return z.frame()[1]
def wait_state(z,label,button,timeout=5):
 end=time.monotonic()+timeout
 while time.monotonic()<end:
  im=frame(z);status=ocr(im,(58,245,278,310));btn=ocr(im,(230,808,530,863))
  if label in status and btn==button:return im
  time.sleep(.2)
 raise RuntimeError('Expected visible app state absent')
def find_dialog(im):
 w,h,p=im
 # Dialog background in this app's dark theme is a large neutral-grey panel.
 rows=[]
 for y in range(h//4,h*3//4,2):
  count=0
  for x in range(w//8,w*7//8,8):
   i=(y*w+x)*3;r,g,b=p[i:i+3]
   if max(r,g,b)-min(r,g,b)<5 and 46<=r<=100:count+=1
  if count>0.65*(w*.75/8):rows.append(y)
 groups=[]
 for y in rows:
  if groups and y-groups[-1][-1]<=4:groups[-1].append(y)
  else:groups.append([y])
 groups=[g for g in groups if g[-1]-g[0]>=90]
 if len(groups)!=1:raise RuntimeError('Dialog panel not uniquely recognized')
 top,bottom=groups[0][0],groups[0][-1];height=bottom-top
 title=ocr(im,(w//8,top,min(w-10,w*7//8),top+int(height*.34)),'6')
 # Only bottom button area, excluding the credential field.
 button=ocr(im,(w*3//5,top+int(height*.72),w-15,bottom),'6')
 print('Dialog labels:',repr(title),repr(button),'panel',top,bottom,flush=True)
 if 'Local pilot authentication' not in title or 'Start' not in button:raise RuntimeError('Normal Start dialog not verified')
 # Locate Start using OCR word coordinates, never inspect credential.
 rect=(w*3//5,top+int(height*.72),w-15,bottom)
 raw=v.png(crop(im,rect))
 p2=subprocess.run(['tesseract','stdin','stdout','--tessdata-dir',str(pathlib.Path.cwd()/'native-tessdata'),'-l','eng','--psm','6','tsv'],input=raw,capture_output=True,timeout=5,check=True)
 import csv,io
 hits=[a for a in csv.DictReader(io.StringIO(p2.stdout.decode()),delimiter='\t') if a.get('text','').strip()=='Start']
 if len(hits)!=1:raise RuntimeError('Start button not uniquely located')
 a=hits[0];return rect[0]+int(a['left'])+int(a['width'])//2,rect[1]+int(a['top'])+int(a['height'])//2
r={'scope':'normal DroidPilot server stop/start on Android-provided virtual display with physical device locked','status':'FAIL'}
initial=power();r['before']=initial
try:
 assert initial['locked'] and initial['non_awake'] and initial['screens'].get(0)=='OFF',initial
 assert boot.ping() and b.cap('jobs')['active']==0
 with v.VirtualSession(s,pkg) as z:
  r['display']=z.did;r['created']=power()
  wait_state(z,'RUNNING','Stop Server')
  z.tap(385,837)
  wait_state(z,'STOPPED','Start Server')
  assert not boot.ping(),'Stop not verified'
  r['stop_verified']=True
  z.tap(385,837);time.sleep(.6)
  im=frame(z)
  try:
   x,y=find_dialog(im)
  except Exception:
   # Keep only top/title and lower buttons, not any credential field.
   p=pathlib.Path.home()/'AI-Workspace/Sandbox/dp-locked-dialog-buttons.png'
   w,h,_=im;p.write_bytes(v.png(crop(im,(0,h*55//100,w,h*75//100))))
   raise
  print('Normal dialog Start located:',x,y,flush=True)
  z.tap(x,y)
  end=time.monotonic()+7
  while time.monotonic()<end:
   assert same_lock(power())
   if boot.ping():break
   time.sleep(.25)
  else:raise RuntimeError('Server startup unverified')
  wait_state(z,'RUNNING','Stop Server')
  r['started']=power()
  r['catalog']=b.cap('catalog')
  r['status']='PASS'
except Exception as e:r['error']=str(e)
finally:
 r['after']=power();r['remaining_displays']=sorted(v.displays(s));r['final_ping']=boot.ping()
 if not r['final_ping'] or not same_lock(r['after']) or r['remaining_displays']!=[0]:r['status']='PARTIAL'
 p=pathlib.Path('acceptance-runs')/('locked-bootstrap-'+uuid.uuid4().hex+'.json')
 p.write_text(json.dumps(r,ensure_ascii=False,indent=2));print(json.dumps({'receipt':str(p),**r},ensure_ascii=False),flush=True)
