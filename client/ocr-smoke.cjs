const root=process.env.HOME+'/AI-Workspace/Runtime/POCO-Agent';
const {call}=require(root+'/poco-android.cjs'),crypto=require('crypto'),assert=require('node:assert/strict');
const token=require('fs').readFileSync(root+'/droidpilot.token','utf8').trim();
const cap=async(op,p)=>(await call('capability',token,8765,{op,...p})).data;
const data_b64='iVBORw0KGgoAAAANSUhEUgAAAtAAAACMAQAAAAB9/6OUAAAEDUlEQVR4nO2ZMXLcNhSGP+xyvCw0WZbuxCOodLc8io6QMp2gnCBH8FHgzqWOAM2kUAnNqKCSFV8KgFwCBBnZidMEr8Hi4fHjTxB4ALFK+FG2+2Hkgi7ogi7ogi7ogi7ogi7o/zv6vt2K/VJ/G1tE5IxIfxTpUSJKRM4H6Y8iIj0APXCUAU4OQImIhYOIcBIRMdfSe/fcItVPiEYD1PR9KuIP+Jo+x5bogNYAfIbPCHDOhT4t/NL50myhpxu48bdb4O2qPr2FNgDCyfR0GvomE2qOLuNdt7nqQZlPidaDDHsRjiIO/fNPHOV8kAHgJD3hSQTCa46s8oUFOO+opnabRoJedOrJS/p71f0Ve6E14NplB4qCm9ilwq2aLbQDcA3olBiF5ufMud1Ah25pofMSOkz6hT1c4hJbzIA52rdaAIMFC6pLQ/NcL2QdvZtC2rFBr4zWjLm8O0DPEAa3rR0Yza7NX5Axmxfh0cpX9NrL3jaVdwfVi6Epa5khYyuB8/R0D9Su6uEequa9ZH7dRL/nLCebDjfsMjbmnh3DVqYDeJymj1QAr4ulcHTouToB6nTm7eL3YV/HX0MN0I/JO0W3BmQHVP3IXwxX0XE9RT2sqL6YGhhyE0/xW+ywoTw3vkzne0A3NvHTzPHPSrXwHEe48UcbbpFHL6xfqtBR4hPTX0KBk1tZCmp3cd1xzibPjtdL5cDNqNJ1gDJv6QBe3T21i5ab+Zv7yFWk8gP7NJ8FQDV7+g4a3LLvruJBMN16zE4JOata90A3TzpHEcteR92vxg4Y9zmdyaJ3qUSbSVm/fNtcz6huZwtCZAcT3U2HcsxO6UUBreYXGUd+lfkUV33AZWDYLHphJpcNP0SuLpTj3GqS6BF9h+/cc01jbUfWssvJsLbrHtFdeqFSehm9sUtZR896th47+p2cZ9U8dhvoduZzZo2SI6zapNr49xa2vxJc/8RGdMPUAdXa6v+daCzTV0Gv4SDi/iV0TejJFgiT3G5fanyxF3HXhuWCN6l2PtjC7s93fqfqpN7m0dXY1Pl6nd1Mmy2yTeqTwPBlYkBR+RTnosghh9uy3axsnJ9vIVUly7roOdkg0ThyYLoV1UD9wluI7xsW6+7nOe0hSecv66uMAqqB8w7Q+YTzNKe98BK97DfeVtZG/1u6r1W26Vmpmlf9+8X1ph8qUO102tC+pBNtnp4UX7oQ6VqW6+59O7vxfRc/22OTDtn0G70BuoYVi2hpVLqbm9AdcAu3lya1jLyZO27jdj6mQsSfrIgZj1pE7EnMnfhDFxn2/sDlIBZCrIhYlIjgD1zctfRwlxy1ENX0tWwYx3klCTWHNFyVv40LuqALuqALuqALuqALuqALuqALuqALuqALuqD/G/Rf6k7dWTaMXx8AAAAASUVORK5CYII=';
const content=Buffer.from(data_b64,'base64'),transfer_id=crypto.randomBytes(16).toString('hex');
const name='ocr-'+transfer_id+'.png',sha256=crypto.createHash('sha256').update(content).digest('hex');
(async()=>{
 await cap('file_begin',{transfer_id,name,sha256,size:content.length});
 await cap('file_chunk',{transfer_id,offset:0,data_b64});
 await cap('file_finish',{transfer_id});
 try{const r=await cap('image_ocr',{name});console.log(r.backend,r.text,r.elapsed_ms);assert.equal(r.text.trim(),'NOVA TEST 5145')}
 finally{assert((await cap('file_remove',{name,sha256,confirmed:true})).verified)}
})().catch(e=>{console.error(e.message);process.exitCode=1});
