"use strict";
const fs=require("node:fs"),path=require("node:path"),crypto=require("node:crypto"),readline=require("node:readline");
const WS=require("ws");
const commands={"ping":"ping","core":"core_info","apps":"ui_apps","ui-current":"ui_current","ui-open":"ui_open","observe":"ui_observe","act":"ui_act","window-shot":"ui_screenshot"};
const token=fs.readFileSync(path.join(__dirname,"droidpilot.token"),"utf8").trim();
if(!/^[a-f0-9]{64}$/.test(token))process.exit(2);
const ws=new WS("ws://127.0.0.1:8765",{headers:{Authorization:"Bearer "+token},handshakeTimeout:5000,maxPayload:2097152});
const requestTimeoutMs=Number(process.env.POCO_TRANSPORT_TIMEOUT_SECONDS??18)*1000;
if(!Number.isFinite(requestTimeoutMs)||requestTimeoutMs<=0||requestTimeoutMs>2147483647)throw Error("Invalid transport timeout");
let pending=null;
function fail(){if(pending){clearTimeout(pending.timer);pending.reject(Error("Connection lost; outcome uncertain"));pending=null;} }
ws.on("error",fail);ws.on("close",fail);
ws.on("message",raw=>{
 if(!pending)return;
 const p=pending;pending=null;clearTimeout(p.timer);
 try{const r=JSON.parse(raw);if(r.id!==p.id)throw Error("Response ID mismatch");if(r.success!==true)throw Error(r.error||"Rejected");p.resolve(r.data);}
 catch(e){p.reject(e)}
});
let opened=false;
const ready=new Promise((resolve,reject)=>{ws.once("open",()=>{opened=true;resolve()});ws.once("error",reject);ws.once("close",()=>reject(Error("Closed")))});
function send(req){
 if(!Object.hasOwn(commands,req.action)||ws.readyState!==WS.OPEN)return Promise.reject(Error("Unavailable command"));
 const id=crypto.randomUUID();
 return new Promise((resolve,reject)=>{
  const timer=setTimeout(()=>{pending=null;reject(Error("Timeout; outcome uncertain"));ws.terminate()},requestTimeoutMs);
  pending={id,resolve,reject,timer};ws.send(JSON.stringify({id,command:commands[req.action],params:req.params??{}}));
 });
}
(async()=>{
 await ready;
 const input=readline.createInterface({input:process.stdin,crlfDelay:Infinity,terminal:false});
 for await(const line of input){
  try{const req=JSON.parse(line);const data=await send(req);console.log(JSON.stringify({ok:true,data}));}
  catch(e){console.log(JSON.stringify({ok:false,error:String(e.message).slice(0,200)}));if(ws.readyState!==WS.OPEN)break;}
 }
 ws.terminate();
})().catch(err=>{
 const code=err?.code, message=String(err?.message||"");
 const transient=!opened&&(["ECONNREFUSED","ECONNRESET","ETIMEDOUT","EHOSTUNREACH","EPIPE"].includes(code)||message==="Opening handshake has timed out");
 const auth=!opened&&/Unexpected server response: (401|403)(?:$|\b)/.test(message);
 console.log(JSON.stringify({ok:false,error:transient?"Session handshake transient; no dispatch":auth?"Session authorization rejected; no retry":opened?"Session failed after connect; outcome uncertain":"Session connection failed; no retry"}));
 process.exitCode=1;ws.terminate()
});
