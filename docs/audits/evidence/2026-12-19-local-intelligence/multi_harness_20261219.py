import subprocess,time,sys,json,re,shlex,uuid,hashlib,base64
from pathlib import Path
root=Path.home()/"AI-Workspace/Knowledge/Local-Intelligence/aicore-probe"
runtime=Path.home()/"AI-Workspace/Repositories/POCO/runtime"
sys.path.insert(0,str(Path.home()/"AI-Workspace/Repositories/POCO/runtime"))
from surface_display import ManagedSurfaceSession,activities
devs=[x.split()[0] for x in subprocess.check_output(["adb","devices"],text=True).splitlines()[1:] if x.endswith("\tdevice")]
assert len(devs)==1
adb=["adb","-s",devs[0]]; transport=tuple(adb+["shell"])
pkg="local.poco.research"; receipts=[]; seen=set(); filename="poco-ai-research-"+uuid.uuid4().hex+".txt"
def cap(args):
 t=time.monotonic()
 p=subprocess.run(["node",str(runtime/"poco-android.cjs"),"capability",json.dumps(args)],cwd=runtime,capture_output=True,text=True,timeout=25)
 try: raw=json.loads(p.stdout if p.returncode==0 else p.stderr)
 except ValueError: raw={"error":"Runtime transport error","exit":p.returncode}
 return raw,round((time.monotonic()-t)*1000)
def dispatch(req):
 op=req["op"]; args=req["args"]; steps=[]
 def call(a):
  r,ms=cap(a);steps.append({"request":a,"response":r,"ms":ms});return r
 if op in ("device","audio_get"):
  r=call({"op":op,**args}); p=r.get("data",{})
  keys=["battery_level","battery_scale","charging"] if op=="device" else ["volume","min","max","verified"]
  ret={k:p[k] for k in keys if k in p} if r.get("ok") else {"error":r.get("error","Capability failed")}
 elif op=="read_report":
  r=call({"op":"file_read","name":filename,"offset":0,"length":32768})
  if r.get("ok"):
   b=base64.b64decode(r["data"]["data_b64"]); ret={"text":b.decode(),"sha256":hashlib.sha256(b).hexdigest(),"eof":r["data"]["eof"]}
  else:ret={"error":"Report could not be read: "+str(r.get("error","unknown")),"fixture_name":filename}
 elif op=="write_report":
  b=args["text"].encode(); h=hashlib.sha256(b).hexdigest(); tid=uuid.uuid4().hex
  r=call({"op":"file_begin","transfer_id":tid,"name":filename,"size":len(b),"sha256":h})
  if r.get("ok") and r["data"].get("state")=="READY" and b:
   r=call({"op":"file_chunk","transfer_id":tid,"offset":0,"data_b64":base64.b64encode(b).decode()})
   if r.get("ok"): r=call({"op":"file_finish","transfer_id":tid})
  if r.get("ok"):
   r=call({"op":"file_info","name":filename})
  ret={"written":True,"sha256":h,"verified":r.get("data",{}).get("sha256")==h} if r.get("ok") else {"error":r.get("error","Write failed")}
 else: ret={"error":"Function was not declared for this experiment"}
 return ret,steps
baseline=subprocess.check_output(adb+["logcat","-d","-s","POCO_AI_MULTI:I"],text=True)
before=activities(transport)
print("fixture",filename,flush=True)
with ManagedSurfaceSession(pkg,width=1080,height=1920,dpi=320,transport=transport) as display:
 print("display",display.did,"physical unchanged",activities(transport).get(0)==before.get(0),flush=True)
 for i in range(360):
  listing=subprocess.run(adb+["shell","run-as",pkg,"ls","files"],capture_output=True,text=True).stdout
  for name in listing.split():
   if not re.fullmatch(r"req5_[0-9a-f-]{36}\.json",name) or name in seen:continue
   seen.add(name); nonce=name[5:-5]; dest="files/res5_"+nonce+".json"
   # Existing response identifies completed prior fixture request; do not replay it.
   if subprocess.run(adb+["shell","run-as",pkg,"test","-f",dest]).returncode==0:continue
   raw=subprocess.check_output(adb+["exec-out","run-as",pkg,"cat","files/"+name]); req=json.loads(raw)
   result,steps=dispatch(req);rec={"request":req,"steps":steps,"returned":result}
   receipts.append(rec);(root/"model-multi-20261219-receipts.json").write_text(json.dumps({"fixture":filename,"receipts":receipts},ensure_ascii=False,indent=2))
   print("executed",json.dumps({"request":req,"returned":result,"ms":sum(x["ms"] for x in steps)}),flush=True)
   tmp="files/res5_"+nonce+".tmp"; inner="cat > "+shlex.quote(tmp)+" && mv "+shlex.quote(tmp)+" "+shlex.quote(dest)
   subprocess.run(adb+["shell","run-as "+pkg+" sh -c "+shlex.quote(inner)],input=json.dumps(result).encode(),check=True)
  logs=subprocess.check_output(adb+["logcat","-d","-s","POCO_AI_MULTI:I"],text=True)
  if logs.startswith(baseline): logs=logs[len(baseline):]
  (root/"device-probe-v5-20261219.log").write_text(logs)
  if "ALL_DONE" in logs:break
  time.sleep(.5)
 print(logs,flush=True)
print("physical unchanged after",activities(transport).get(0)==before.get(0),flush=True)
