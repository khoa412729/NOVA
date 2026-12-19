import subprocess,re,json,time,sys
from pathlib import Path
root=Path(__file__).resolve().parent
out=[]
def cmd(args):
 try:return subprocess.check_output(args,text=True,stderr=subprocess.STDOUT,timeout=10)
 except Exception as e:return str(e)
def capture(phase):
 t=time.time()
 tmp=cmd(['adb','shell','cat','/proc/meminfo'])
 guest=Path('/proc/meminfo').read_text()
 keys={'MemTotal','MemAvailable','SwapTotal','SwapFree'}
 def mem(s):return {k:int(v) for k,v in re.findall(r'^(\w+):\s+(\d+)',s,re.M) if k in keys}
 def pss(pkg):
  return [l.strip() for l in cmd(['adb','shell','dumpsys','meminfo',pkg]).splitlines() if 'TOTAL PSS:' in l or 'TOTAL RSS:' in l]
 battery=cmd(['adb','shell','dumpsys','battery'])
 therm=cmd(['adb','shell','dumpsys','thermalservice'])
 cpu=cmd(['adb','shell','dumpsys','cpuinfo'])
 out.append(dict(epoch_s=t,phase=phase,guest_kib=mem(guest),android_kib=mem(tmp),app_pss=pss('local.poco.research'),aicore_pss=pss('com.google.android.aicore'),battery=[l.strip() for l in battery.splitlines() if re.match(r'\s*(AC powered|USB powered|Wireless powered|status|level|voltage|temperature|Charge counter):',l)],thermal=[l.strip() for l in therm.splitlines() if 'Thermal Status:' in l or re.search(r'mName=(CPU|GPU|NPU|BATTERY),',l)],cpuinfo=[l.strip() for l in cpu.splitlines() if re.search(r'/local\.poco\.research|/com\.google\.android\.aicore',l)]))
 (root/'rag-profile-v13.json').write_text(json.dumps(out,indent=2))
 print(phase,'samples',len(out),'android_mem_kib',out[-1]['android_kib'],'guest',out[-1]['guest_kib'],flush=True)
capture('pre')
p=subprocess.Popen([sys.executable,'run_rag_v13.py'])
while p.poll() is None:
 capture('during')
 time.sleep(4)
capture('post')
print('harness exit',p.returncode,flush=True)
sys.exit(p.returncode)
