import subprocess,time,sys
from pathlib import Path
root=Path.home()/"AI-Workspace/Knowledge/Local-Intelligence/acceleration-apk-20261219"
sys.path.insert(0,str(Path.home()/"AI-Workspace/Repositories/POCO/runtime"))
from surface_display import ManagedSurfaceSession,activities
devs=[x.split()[0] for x in subprocess.check_output(["adb","devices"],text=True).splitlines()[1:] if x.endswith("\tdevice")]
assert len(devs)==1
adb=["adb","-s",devs[0]];transport=tuple(adb+["shell"]);pkg="local.poco.research"
before=activities(transport)
with ManagedSurfaceSession(pkg,width=1080,height=1920,dpi=320,transport=transport) as disp:
 print("display",disp.did,"physical unchanged",activities(transport).get(0)==before.get(0),flush=True)
 pid=subprocess.check_output(adb+["shell","pidof",pkg],text=True).strip().split()[0]
 for i in range(7200):
  logs=subprocess.check_output(adb+["logcat","-d","--pid",pid,"-s","POCO_AI_APIS:I","POCO_AI_MEMORY:I","System.out:I"],text=True)
  (root/"device-agent-memory-v10.log").write_text(logs)
  if "MEMORY_ALL_DONE" in logs:break
  time.sleep(.25)
 print(logs,flush=True)
print("physical unchanged after",activities(transport).get(0)==before.get(0),flush=True)

