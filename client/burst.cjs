const fs=require('fs'),root=process.env.HOME+'/AI-Workspace/Runtime/POCO-Agent';
const WS=require(root+'/node_modules/ws');
const token=fs.readFileSync(root+'/droidpilot.token','utf8').trim();
const ws=new WS('ws://127.0.0.1:8765',{headers:{Authorization:'Bearer '+token},handshakeTimeout:5000});
const count=Number(process.argv[2]||32), pending=new Set(),received=new Set();
let busy=0,ok=0,other=0;
const timer=setTimeout(()=>ws.terminate(),18000);
ws.on('open',()=>{for(let i=0;i<count;i++){
 const id=String(i); pending.add(id);
 ws.send(JSON.stringify({id,command:'capability',params:{op:'device'},expiresAtMs:Date.now()+18000}));
}});
ws.on('message',raw=>{
 const r=JSON.parse(raw);
 if(!pending.delete(r.id))throw Error('Unexpected response ID');
 if(r.success)ok++;else if(/busy/i.test(r.error))busy++;else other++;
 if(!pending.size)ws.close(1000);
});
ws.on('close',code=>{clearTimeout(timer);console.log({code,ok,busy,other,missing:pending.size});process.exitCode=Number(code!==1000||other>0||pending.size>0||!ok)});
