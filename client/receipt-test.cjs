const root=process.env.HOME+'/AI-Workspace/Runtime/POCO-Agent';
const {call,sequence}=require(root+'/poco-android.cjs');
const token=require('fs').readFileSync(root+'/droidpilot.token','utf8').trim();
const assert=require('node:assert/strict'),crypto=require('crypto');
const transfer_id=crypto.randomBytes(16).toString('hex'),name='receipt-'+transfer_id+'.bin';
const content=crypto.randomBytes(37596),sha256=crypto.createHash('sha256').update(content).digest('hex');
const cap=async(op,p)=>{const r=await call('capability',token,8765,{op,...p});assert.equal(r.status,'COMPLETED');return r.data};
(async()=>{
 const job={job_id:transfer_id};
 await assert.rejects(call('job-status',token,8765,job),e=>e.status==='FAILED'&&e.data.state==='NOT_FOUND');
 const seq=await sequence([{action:'job-status',params:job}],token);
 assert.equal(seq[0].ok,false);assert.equal(seq[0].data.state,'NOT_FOUND');assert.equal(seq[0].status,'FAILED');
 console.log('missing job single + sequence PASS');
 const meta={name,sha256,size:content.length};
 const start=()=>cap('file_begin',{...meta,transfer_id});
 assert.equal((await start()).offset,0);
 const chunk=(offset,b)=>cap('file_chunk',{offset,transfer_id,data_b64:b.toString('base64')});
 const first=content.subarray(0,32768);
 await chunk(0,first);
 assert.equal((await chunk(0,first)).offset,32768);
 assert.equal((await start()).offset,32768);
 await chunk(32768,content.subarray(32768));
 try {
  for(let i=0;i<2;i++)assert.deepEqual(await cap('file_finish',{transfer_id}),meta);
  assert.deepEqual(await cap('file_info',{name}),meta);
  console.log('resume + duplicate chunk + duplicate finish + SHA256 PASS');
 } finally {
  assert((await cap('file_remove',{name,sha256,confirmed:true})).verified);
  console.log('cleanup PASS');
 }
 await assert.rejects(cap('file_finish',{transfer_id}));
 console.log('stale receipt rejected PASS');
})().catch(e=>{console.error(e.message,e.status);process.exitCode=1});
