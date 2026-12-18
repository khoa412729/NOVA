const fs=require('fs'),root=process.env.HOME+'/AI-Workspace/Runtime/POCO-Agent';
const {call,sequence}=require(root+'/poco-android.cjs');
const token=fs.readFileSync(root+'/droidpilot.token','utf8').trim();
const start=Date.now();
Promise.all(Array.from({length:32},(_,i)=>i%2?
 call('capability',token,8765,{op:'device'}):
 sequence([{action:'capability',params:{op:'device'}}],token).then(x=>x[0])
)).then(out=>{
 const ok=out.filter(x=>x.ok&&x.data).length;
 console.log({ok,ms:Date.now()-start});if(ok!==32)process.exitCode=1
}).catch(e=>{console.error(e.message);process.exitCode=1});
