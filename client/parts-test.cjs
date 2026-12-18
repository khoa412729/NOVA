const root=process.env.HOME+'/AI-Workspace/Runtime/POCO-Agent';
const {call}=require(root+'/poco-android.cjs'),crypto=require('crypto'),assert=require('node:assert/strict');
const token=require('fs').readFileSync(root+'/droidpilot.token','utf8').trim();
const cap=async(op,p={})=>(await call('capability',token,8765,{op,...p})).data;
const prefix='verify-'+crypto.randomBytes(12).toString('hex');
const list=async()=> (await cap('file_list')).files.filter(f=>f.name.startsWith(prefix+'-'));
const rm=async f=>assert((await cap('file_remove',{name:f.name,sha256:f.sha256,confirmed:true})).verified);
(async()=>{
 const source=await cap('file_info',{name:'nova-split-fixture-v516.apks'});
 const unpack=async()=> (await cap('apk_unpack',{...source,prefix})).files;
 assert.equal((await list()).length,0);
 try{
  const first=await unpack(),second=await unpack();
  assert(first.length>1 && first.every(x=>!x.reused));
  assert(second.every(x=>x.reused));
  assert.deepEqual(first.map(x=>x.sha256),second.map(x=>x.sha256));
  assert.equal((await list()).length,first.length);
  console.log('parts',first.length,'all reused PASS');
  const last=first.at(-1);
  await rm(last);
  const content=crypto.randomBytes(26),transfer_id=crypto.randomBytes(16).toString('hex');
  const sha256=crypto.createHash('sha256').update(content).digest('hex');
  await cap('file_begin',{transfer_id,name:last.name,size:content.length,sha256});
  await cap('file_chunk',{transfer_id,offset:0,data_b64:content.toString('base64')});
  await cap('file_finish',{transfer_id});
  await assert.rejects(unpack);
  assert.equal((await cap('file_info',{name:last.name})).sha256,sha256);
  assert.equal((await cap('file_info',{name:first[0].name})).sha256,first[0].sha256);
  console.log('collision preserved both files PASS');
 }finally{
  for(const f of await list())await rm(await cap('file_info',{name:f.name}));
  assert.equal((await list()).length,0);
  console.log('cleanup PASS');
 }
})().catch(e=>{console.error(e.message);process.exitCode=1});
