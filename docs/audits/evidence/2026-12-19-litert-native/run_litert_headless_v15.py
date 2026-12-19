import subprocess,time,sys,shlex
from pathlib import Path
root=Path.home()/"AI-Workspace/Knowledge/Local-Intelligence/acceleration-apk-20261219"
sys.path.insert(0,str(Path.home()/"AI-Workspace/Repositories/POCO/runtime"))
from surface_display import secondary_display,startup_context,activities,shell
devs=[x.split()[0] for x in subprocess.check_output(["adb","devices"],text=True).splitlines()[1:] if x.endswith("\tdevice")]
assert len(devs)==1
adb=["adb","-s",devs[0]];transport=tuple(adb+["shell"]);pkg="local.poco.research"
before,initial,component,surfaces,apk=startup_context(pkg,transport)
assert initial.get(0)!=pkg
with secondary_display(transport,apk,"1080x1920/320",before) as (did,worker,touch):
 print("display",did,"surfaces",shell("dumpsys SurfaceFlinger --display-id",read_only=True,transport=transport),flush=True)
 print(shell(f"am start -W --display {did} -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n "+shlex.quote(component),transport=transport),flush=True)
 print("display target verified",activities(transport).get(did)==pkg,"physical unchanged",activities(transport).get(0)==initial.get(0),flush=True)
 assert activities(transport).get(did)==pkg
 pid=subprocess.check_output(adb+["shell","pidof",pkg],text=True).strip().split()[0]
 for i in range(480):
  logs=subprocess.check_output(adb+["logcat","-d","--pid",pid,"-s","POCO_AI_LITERT:I","System.out:I"],text=True)
  (root/"device-litert-v15.log").write_text(logs)
  if "LITERT_ALL_DONE" in logs:break
  time.sleep(.25)
 print(logs,flush=True)
print("physical unchanged after",activities(transport).get(0)==initial.get(0),flush=True)

