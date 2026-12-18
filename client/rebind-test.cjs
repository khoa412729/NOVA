const fs=require('fs'),crypto=require('crypto'),assert=require('assert/strict'),{execFileSync}=require('child_process');
const root=process.env.HOME+'/AI-Workspace/Runtime/POCO-Agent',token=fs.readFileSync(root+'/droidpilot.token','utf8').trim(),{call}=require(root+'/poco-android.cjs');
const adb=(...args)=>execFileSync('adb',['shell',...args],{encoding:'utf8'}).trim();
const key='enabled_accessibility_services',svc='com.mobilemcp.pro/com.mobilemcp.pro.service.MobileAccessibilityService';
const setting=()=>adb('settings','get','secure',key);
const record=()=>adb('dumpsys','activity','services','com.mobilemcp.pro').match(/ServiceRecord\{(\w+) u0 com.mobilemcp.pro\/\.service.MobileAccessibilityService/)?.[1];
const send=async(a,p)=>{try{return (await call(a,token,8765,p)).data}catch(e){if(e.data)return e.data;throw e}};
const wait=ms=>new Promise(r=>setTimeout(r,ms));
(async()=>{
 const cancelOffline=process.argv.includes('--cancel-offline');
 const old=setting(),pid=adb('pidof','com.mobilemcp.pro'),first=record();
 assert(old.split(':').includes(svc)&&first);
 const pkg=(await send('ui-current')).package;
 const frame=await send('observe',{package:pkg,include_text:true});
 const nodes=frame.nodes;
 const label=nodes.map(n=>n.description).find(x=>x&&x.length<50&&nodes.filter(n=>n.description===x||n.text===x).length===1);
 assert(label&&!frame.truncated&&!frame.sensitive_fields_omitted&&frame.geometry.window_bounds_verified,'no unique accessible control');
 const job_id=crypto.randomBytes(16).toString('hex'),id={job_id};
 const step=label=>({action:'assert',timeout_ms:18000,post:{package:pkg,label}});
 const plan={job_id,budget_ms:22000,steps:[step(label),step(job_id)]};
 const job=send('job-run',plan).catch(e=>({error:e.message}));
 const status=()=>send('job-status',id);
 let before;
 for(let i=0;i<15;i++){await wait(100);before=await status();if(before.active_step===1)break}
 console.log(job_id,'before',pid,first,before.state,before.active_step,before.receipts?.length);
 assert(before.active_step===1&&before.state==='RUNNING');
 let down;
 try{
  adb('settings','put','secure',key,old.split(':').filter(x=>x!==svc).join(':'));
  await wait(700);
  down=!record();
  const during=await status();
  assert.equal(during.state,'RUNNING');
  assert.deepEqual(during.receipts,before.receipts);
  assert((await send('capability',{op:'jobs'})).active>=1);
  console.log('status and summary while unbound PASS');
  if(cancelOffline){
   assert((await send('job-cancel',id)).cancel_requested);
   assert.equal((await job).state,'CANCELLED');
   assert.equal((await status()).state,'CANCELLED');
   console.log('offline cancellation PASS');
  }
  console.log('unbound',down,'socket',(await send('capability',{op:'device'})).sdk);
 }finally{adb('settings','put','secure',key,old)}
 let second;
 for(let i=0;i<20&&!second;i++){await wait(150);second=record()}
 const after=await status(),pid2=adb('pidof','com.mobilemcp.pro');
 console.log('after',pid2,second,after.state,after.active_step,after.receipts?.length,'restored',setting()===old);
 if(!cancelOffline)await send('job-cancel',id);
 const result=await job,last=await status();
 console.log('final',result.state,last.state,last.reason,last.next_step,last.receipts?.length);
 assert(down&&second&&second!==first&&pid===pid2&&old===setting());
 assert.equal(after.state,cancelOffline?'CANCELLED':'RUNNING');assert.equal(after.active_step,1);
 assert.deepEqual(before.receipts,after.receipts);assert.deepEqual(last.receipts,before.receipts);
 assert.equal(last.state,'CANCELLED');assert.equal(last.next_step,1);
 assert.equal(last.plan_sha256,before.plan_sha256);
 console.log('PASS');
})().catch(e=>{console.error(e.message);process.exitCode=1});
