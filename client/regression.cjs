const fs=require('fs'),path=require('path'),assert=require('assert');
const root=path.join(process.env.HOME,'AI-Workspace/Runtime/POCO-Agent');
const WS=require(path.join(root,'node_modules/ws'));
const token=fs.readFileSync(path.join(root,'droidpilot.token'),'utf8').trim();
const ws=new WS('ws://127.0.0.1:8765',{headers:{Authorization:'Bearer '+token}});
const ops=['adb_probe','device','adb_status','network','catalog','device','adb_probe','device','adb_status','network','catalog','device'];
const pending=new Set(ops.map((_,i)=>String(i)));
const start=Date.now();
ws.on('error',e=>console.error('socket',e.code||e.name));
ws.on('close',code=>{
 if(pending.size){console.error('closed',code,'pending',Array.from(pending));clearTimeout(timer);process.exitCode=1;}
});
const timer=setTimeout(()=>{throw Error('pending '+[...pending])},18000);
ws.on('open',()=>ops.forEach((op,i)=>ws.send(JSON.stringify({command:'capability',id:String(i),params:{op},expiresAtMs:i===1?start-1:start+18000}))));
ws.on('message',raw=>{
 const r=JSON.parse(raw);assert(pending.delete(r.id));const op=ops[r.id];
 console.log(op,r.id,r.success,Date.now()-start,r.data?.probe_error||r.error||'');
 if(r.id==='1')assert(!r.success&&/Expired/.test(r.error));
 else {assert(r.success,op+" "+r.id+" "+r.error);if(op==='adb_probe')assert(r.data.outcome_verified)}
 if(!pending.size){clearTimeout(timer);ws.close();console.log('PASS')}
});
