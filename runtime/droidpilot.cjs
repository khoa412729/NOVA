const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto");
const WS=require("ws");
const requestTimeoutMs=Number(process.env.POCO_TRANSPORT_TIMEOUT_SECONDS??18)*1000;
if(!Number.isFinite(requestTimeoutMs)||requestTimeoutMs<=0||requestTimeoutMs>2147483647)throw Error("Invalid transport timeout");

function capabilityTimeout(action,params) {
 if(action==="job-run")return Number(params?.budget_ms??60000)+8000;
 if(process.env.POCO_TRANSPORT_TIMEOUT_SECONDS!==undefined)return requestTimeoutMs;
 if(action==="capability" && /^apk_(install|update|reconcile|download|prepare|check|release|source_search|community_config)/.test(params?.op??""))
   return Math.max(requestTimeoutMs,600000);
 return requestTimeoutMs;
}
const commands={"capability":["capability"],"job-run":["job_run"],"job-status":["job_status"],"job-cancel":["job_cancel"],"apps":["ui_apps"],"ui-open":["ui_open"],"install-apk":["ui_install_apk"],"ui-current":["ui_current"],"observe":["ui_observe"],"act":["ui_act"],"window-shot":["ui_screenshot"],"focus-self":["messenger_self_focus"],"probe-self":["messenger_self_probe"],"core":["core_info"],"open-fixture":["open_fixture"],"read-self":["messenger_read_self"],"tree":["get_ui_tree"],"find":["find_element"],"click":["click_element"],"focus":["get_focused"],"set-text":["set_text"],"type-text":["type_text"],"tap":["tap"],"long-press":["long_press"],"swipe":["swipe"],"scroll":["scroll"],"pinch":["pinch"],"key":["press_key"],"wait":["wait_for_element"],"screenshot":["screenshot"],"draft-test":["messenger_self_draft_test"],"prepare-self":["messenger_self_prepare"],"ping":["ping"],"device":["get_device_info"],"foreground":["foreground_package"],"open-messenger":["open_app",{package:"com.facebook.orca"}],"open-settings":["open_app",{package:"com.android.settings"}]};
// Replay only a matching, explicit pre-admission rejection. Never extend the deadline.
function delivery(ws,request,active) {
 const payload=JSON.stringify(request);
 let delay=8, scheduled;
 function send(){
  scheduled=undefined;
  if(active() && ws.readyState===WS.OPEN && Date.now()<request.expiresAtMs) ws.send(payload);
 }
 function retry(response){
  if(response.id!==request.id || response.success!==false ||
     response.error!=="Busy: request not queued")return false;
  if(scheduled)return true;
  const wait=Math.ceil(delay*(0.5+Math.random()));
  if(Date.now()+wait>=request.expiresAtMs)return false;
  scheduled=setTimeout(send,wait);
  delay=Math.min(delay*2,500);
  return true;
 }
 return {send,retry,cancel:()=>clearTimeout(scheduled)};
}
function failure(r) {
 return Object.assign(Error(r.error||"Command failed"),{status:r.status,data:r.data,id:r.id});
}
function call(action,token,port=8765,customParams=undefined) {
 if(!Object.hasOwn(commands,action)||!/^[0-9a-f]{64}$/.test(token)) return Promise.reject(new Error("Invalid action/token"));
 const [command,defaults]=commands[action],id=crypto.randomUUID();
 const params=defaults??customParams;
 if(action==="job-run" && (!Number.isSafeInteger(params?.budget_ms??60000)||(params?.budget_ms??60000)<1||(params?.budget_ms??60000)>2147470000))return Promise.reject(new Error("Invalid request duration"));
 return new Promise((resolve,reject)=>{
  const ws=new WS("ws://127.0.0.1:"+port,{headers:{Authorization:"Bearer "+token},handshakeTimeout:5000,maxPayload:2097152});
  let done=false;
  const finish=(error,data)=>{if(done)return;done=true;deliveryState.cancel();clearTimeout(timer);ws.terminate();if(error)reject(error);else resolve(data)};
  const timeout=capabilityTimeout(action,params);
  const expiresAtMs=Date.now()+timeout;
  const timer=setTimeout(()=>finish(new Error("Timeout "+id+"; an in-flight operation may still finish")),timeout);
  const deliveryState=delivery(ws,{id,command,params,expiresAtMs},()=>!done);
  ws.on("open",deliveryState.send);
  ws.on("message",raw=>{try{const res=JSON.parse(raw);if(deliveryState.retry(res))return;if(res.id!==id)throw Error("Unverified response");if(res.success!==true)throw failure(res);finish(null,{ok:true,action,status:res.status,data:res.data})}catch(e){finish(e)}});
  ws.on("error",()=>finish(Error("Local connection failed")));
  ws.on("close",()=>finish(Error("Connection closed")));
 });
}
// One authenticated socket per finite sequence; no retry of side effects.
async function sequence(steps,token,port=8765) {
 if(!Array.isArray(steps)||steps.length<1||steps.length>30||!steps.every(s=>Object.hasOwn(commands,s.action))||!/^[0-9a-f]{64}$/.test(token)) throw Error("Invalid sequence");
 const ws=new WS("ws://127.0.0.1:"+port,{headers:{Authorization:"Bearer "+token},handshakeTimeout:5000,maxPayload:2097152});
 let pending=null,closed=false;
 const fail=err=>{closed=true;if(pending){const p=pending;pending=null;p.delivery.cancel();clearTimeout(p.timer);p.reject(err)}};
 ws.on("error",()=>fail(Error("Connection failed")));ws.on("close",()=>fail(Error("Connection closed")));
 try {
  await new Promise((resolve,reject)=>{ws.once("open",resolve);ws.once("error",reject);ws.once("close",()=>reject(Error("Connection closed")))});
  ws.on("message",raw=>{if(!pending)return;const p=pending;try{const r=JSON.parse(raw);if(p.delivery.retry(r))return;if(r.id!==p.id)throw Error("Response ID mismatch");pending=null;p.delivery.cancel();clearTimeout(p.timer);r.success===true?p.resolve(r):p.reject(failure(r))}catch(e){pending=null;p.delivery.cancel();clearTimeout(p.timer);p.reject(e)}});
  const out=[];
  for(const step of steps) {
   if(closed)throw Error("Connection closed");
   const [command,defaults]=commands[step.action],id=crypto.randomUUID(),t=performance.now();
   try {
    const timeout=capabilityTimeout(step.action,defaults??step.params);
    const response=await new Promise((resolve,reject)=>{
     const state=delivery(ws,{id,command,params:defaults??step.params,expiresAtMs:Date.now()+timeout},()=>pending?.id===id);
     const timer=setTimeout(()=>{state.cancel();pending=null;reject(Error("Timeout "+id+"; check outcome before retry"))},timeout);
     pending={id,resolve,reject,timer,delivery:state};
     state.send();
    });
    out.push({action:step.action,ok:true,ms:Math.round(performance.now()-t),status:response.status,data:response.data});
   }catch(e){out.push({action:step.action,ok:false,reason:e.message,status:e.status,data:e.data});break}
  }
  return out;
 }finally{ws.terminate()}
}
module.exports={call,sequence};
if(require.main===module){try{const token=fs.readFileSync(path.join(__dirname,"droidpilot.token"),"utf8").trim();(process.argv[2]==="--ping-batch"?sequence(Array.from({length:20},()=>({action:"ping"})),token):call(process.argv[2],token,8765,process.argv[3]?JSON.parse(process.argv[3]):undefined)).then(r=>console.log(JSON.stringify(r))).catch(e=>{console.error(e.status?JSON.stringify({ok:false,status:e.status,error:e.message,data:e.data}):e.message);process.exitCode=1})}catch(e){console.error("Missing local token");process.exitCode=1}}
