const root=require('node:path').resolve(__dirname,'../runtime');
const WS=require(root+'/node_modules/ws'), assert=require('node:assert/strict');
const {call,sequence}=require(root+'/poco-android.cjs');
const server=new WS.Server({host:'127.0.0.1',port:0});
let sent=[],mode;
server.on('connection',ws=>ws.on('message',m=>{
 const q=JSON.parse(m);
 sent.push(q);
 if(mode==='lost') return ws.close();
 if(mode==='unknown') return ws.send(JSON.stringify({id:q.id,success:false,error:'Outcome uncertain'}));
 if(sent.length===1)return ws.send(JSON.stringify({id:q.id,success:false,error:'Busy: request not queued'}));
 ws.send(JSON.stringify({id:q.id,success:true,data:{ok:true}}));
}));
server.on('listening',async()=>{
 try {
 const port=server.address().port, token='0'.repeat(64);
 for(const batch of [false,true])for(mode of ['busy','unknown','lost']){
  sent=[];
  let ok=false;
  try{ok=batch?(await sequence([{action:'ping'}],token,port))[0]?.ok:(await call('ping',token,port)).ok}catch{}
  assert.equal(Boolean(ok),mode==='busy');
  assert.equal(sent.length,mode==='busy'?2:1);
  if(mode==='busy')assert.deepEqual(sent[0],sent[1]);
  console.log(batch?'sequence':'single',mode,'PASS');
 }
 } finally {server.close()}
});
