const http=require('http'),fs=require('fs'),assert=require('assert');
const root=process.env.HOME+'/AI-Workspace/Runtime/POCO-Agent';
const WS=require(root+'/node_modules/ws');
const token=fs.readFileSync(root+'/droidpilot.token','utf8').trim();
let opened=false,closed=false,expired=false;
const server=http.createServer((req,res)=>{
 opened=true;
 const timer=setInterval(()=>res.write(Buffer.alloc(4096)),30);
 res.on('close',()=>{closed=true;clearInterval(timer)});
});
setTimeout(()=>{console.log({opened,closed,expired});process.exit(1)},5000).unref();
server.listen(0,'127.0.0.1',()=>{
 const ws=new WS('ws://127.0.0.1:8765',{headers:{Authorization:'Bearer '+token}});
 ws.on('open',()=>ws.send(JSON.stringify({command:'capability',id:'deadline',expiresAtMs:Date.now()+600,params:{op:'apk_download',name:'test-'+Date.now()+'.apk',url:'http://127.0.0.1:'+server.address().port+'/slow.apk'}})));
 ws.on('message',raw=>{
  const r=JSON.parse(raw);console.log(r.error);
  expired=!r.success&&/expired/i.test(r.error);ws.close();
  setTimeout(()=>{console.log({opened,closed,expired});assert(opened&&closed&&expired);server.close()},300);
 });
});
