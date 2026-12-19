import subprocess,time,sys,shlex,json
from pathlib import Path
root=Path.home()/"AI-Workspace/Knowledge/Local-Intelligence/acceleration-apk-20261219"
sys.path.insert(0,str(Path.home()/"AI-Workspace/Repositories/POCO/runtime"))
from surface_display import secondary_display,startup_context,activities,shell
devs=[x.split()[0] for x in subprocess.check_output(["adb","devices"],text=True).splitlines()[1:] if x.endswith("\tdevice")]
assert len(devs)==1
adb=["adb","-s",devs[0]];transport=tuple(adb+["shell"]);pkg="local.poco.research"
def state():
 return shell("dumpsys power | grep -m1 mWakefulness; dumpsys window policy | grep -E 'mShowingLockscreen|mKeyguardShowing|mOccluded' | head -6",read_only=True,transport=transport)
def sample(pid=None):
 cmd="grep -E '^(MemAvailable|SwapFree):' /proc/meminfo; dumpsys battery | grep -E 'level:|temperature:|USB powered:|AC powered:'; dumpsys thermalservice | grep -E 'Thermal Status|Temperature.*(CPU|GPU|SKIN|BATTERY)' | head -15"
 if pid:cmd+=f"; dumpsys meminfo {pid} | grep -m1 'TOTAL PSS'"
 return dict(wall=time.time(),android=shell(cmd,read_only=True,transport=transport),guest=Path("/proc/meminfo").read_text().split("MemAvailable:")[1].splitlines()[0],state=state())
before,initial,component,surfaces,apk=startup_context(pkg,transport)
print("before state",state(),flush=True)
assert initial.get(0)!=pkg
with open(root/"resource-litertlm-v16.jsonl","w") as res:
 res.write(json.dumps(sample())+"\n");res.flush()
 with secondary_display(transport,apk,"1080x1920/320",before) as (did,worker,touch):
  print("display",did,flush=True)
  print(shell(f"am start -W --display {did} -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n "+shlex.quote(component),transport=transport),flush=True)
  print("display target verified",activities(transport).get(did)==pkg,"physical unchanged",activities(transport).get(0)==initial.get(0),flush=True)
  pids=subprocess.check_output(adb+["shell","pidof",pkg],text=True).strip().split()
  if not pids: print("NO RESEARCH PROCESS",flush=True);raise RuntimeError("No research process after launch")
  pid=pids[0];print("PID",pid,flush=True)
  start=time.monotonic();last=0
  while True:
   logs=subprocess.check_output(adb+["logcat","-d","--pid",pid,"-s","POCO_AI_LITERTLM:I","System.out:I"],text=True)
   (root/"device-litertlm-v16.log").write_text(logs)
   if time.monotonic()-last>5:
    res.write(json.dumps(sample(pid))+"\n");res.flush();last=time.monotonic()
   if "LITERTLM_ALL_DONE" in logs:break
   if subprocess.run(adb+["shell","kill","-0",pid],capture_output=True).returncode!=0:
    # shell kill -0 may be denied across UIDs; use observed pidof instead
    if pid not in subprocess.run(adb+["shell","pidof",pkg],capture_output=True,text=True).stdout.split():
     print("PROCESS EXIT",flush=True);break
   if time.monotonic()-start>360:print("FIXTURE TIMEOUT; log retained",flush=True);break
   time.sleep(.5)
  print(logs,flush=True)
 res.write(json.dumps(sample())+"\n")
print("physical unchanged after",activities(transport).get(0)==initial.get(0),"after state",state(),flush=True)

