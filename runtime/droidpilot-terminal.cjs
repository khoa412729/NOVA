#!/usr/bin/env node
const fs = require("node:fs"), path = require("node:path");
const WS = require("ws");
const token = fs.readFileSync(path.join(__dirname,"droidpilot.token"),"utf8").trim();
if (!/^[0-9a-f]{64}$/.test(token)) throw Error("Invalid local connection identity");
const args = process.argv.slice(2);
let forceTTY = null;
if (args[0] === "-t" || args[0] === "-T") forceTTY = args.shift() === "-t";
const useTTY = forceTTY ?? (!args.length && Boolean(process.stdin.isTTY));
const size = () => ({rows:process.stdout.rows || 24,cols:process.stdout.columns || 80});
const ttyRaw = useTTY && process.stdin.isTTY && typeof process.stdin.setRawMode === "function";
function restoreTTY() { if(ttyRaw)process.stdin.setRawMode(false); }
process.on("exit",restoreTTY);
const argv = args[0] === "-c" ? ["/system/bin/sh","-c",args.slice(1).join(" ")] : args.length ? args : ["/system/bin/sh"];
const androidSocket=process.env.POCO_ANDROID_SOCKET || process.env.NOVA_ANDROID_SOCKET;
const endpoint = androidSocket ? "ws+unix://"+androidSocket+":/" : "ws://127.0.0.1:"+(process.env.POCO_PORT || 8765);
const ws = new WS(endpoint,{headers:{Authorization:"Bearer "+token},handshakeTimeout:5000});
let done=false;
const send = (op,extra={}) => { if(!done && ws.readyState===WS.OPEN)ws.send(JSON.stringify({command:"terminal",params:{op,...extra}})); };
function finish(code) {
 if(done)return;done=true;restoreTTY();process.stdin.pause();process.exitCode=code;ws.close();
}
ws.on("open",()=>send("open",{argv,...(useTTY?size():{})}));
ws.on("message",raw=>{
 // The server drains both output streams before exit. A late response to
 // stdin EOF or resize may still arrive during the WebSocket close handshake.
 if(done)return;
 try{
  const msg=JSON.parse(raw);
  switch(msg.event){
   case "ready":
    if(ttyRaw)process.stdin.setRawMode(true);
    if(useTTY)process.stdout.on("resize",()=>send("resize",size()));
    process.stdin.on("data",data=>send("stdin",{data:Buffer.from(data).toString("base64")}));
    process.stdin.on("end",()=>send("eof"));
    process.stdin.resume();break;
   case "stdout":process.stdout.write(Buffer.from(msg.data,"base64"));break;
   case "stderr":process.stderr.write(Buffer.from(msg.data,"base64"));break;
   case "exit":finish(msg.code);break;
   case "error":process.stderr.write(String(msg.message)+"\n");finish(1);break;
   default:throw Error("Unexpected terminal response");
  }
 }catch(e){process.stderr.write(e.message+"\n");finish(1)}
});
ws.on("error",e=>{if(!done){process.stderr.write(e.message+"\n");finish(1)}});
ws.on("close",()=>{if(!done){process.stderr.write("Terminal connection closed\n");finish(1)}});
for(const sig of ["SIGINT","SIGTERM"])process.on(sig,()=>{send("terminate");finish(sig==="SIGINT"?130:143)});
