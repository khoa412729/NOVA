"use strict";
const readline=require("node:readline");
const {connect,identity}=require("./droidpilot.cjs");
let opened=false;
(async()=>{
 const session=await connect(identity());
 opened=true;
 try {
  const input=readline.createInterface({input:process.stdin,crlfDelay:Infinity,terminal:false});
  for await(const line of input){
   try {
    const req=JSON.parse(line);
    console.log(JSON.stringify(await session.execute(req.action,req.params)));
   } catch(e) {
    console.log(JSON.stringify({ok:false,error:String(e.message).slice(0,200),status:e.status,data:e.data}));
   }
  }
 }finally{session.close()}
})().catch(err=>{
 const code=err?.code, message=String(err?.message||"");
 const transient=!opened&&(["ECONNREFUSED","ECONNRESET","ETIMEDOUT","EHOSTUNREACH","EPIPE"].includes(code)||message==="Opening handshake has timed out");
 const auth=!opened&&/Unexpected server response: (401|403)(?:$|\b)/.test(message);
 console.log(JSON.stringify({ok:false,error:transient?"Session handshake transient; no dispatch":auth?"Session authorization rejected; no retry":opened?"Session failed after connect; outcome uncertain":"Session connection failed; no retry"}));
 process.exitCode=1;
});
