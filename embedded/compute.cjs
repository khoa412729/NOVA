'use strict';
const {Client,utils} = require('ssh2');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const {pipeline} = require('node:stream/promises');
const {once} = require('node:events');
const {promisify} = require('node:util');
const {setTimeout: sleep} = require('node:timers/promises');
const dir = path.join(process.env.HOME, '.nova-debian');
const identity = path.join(dir,'client');
const profile = path.join(dir,'profile.json');
const failure = code => Object.assign(new Error(code),{code});

function provision() {
  fs.mkdirSync(dir,{recursive:true,mode:0o700});
  if (!fs.existsSync(identity)) {
    const pair = utils.generateKeyPairSync('ed25519');
    try { fs.writeFileSync(identity,pair.private,{mode:0o600,flag:'wx'}); }
    catch(e) { if(e.code!=='EEXIST')throw e; }
  }
  const key = utils.parseKey(fs.readFileSync(identity));
  if(key instanceof Error) throw key;
  return {public_key:key.type+' '+key.getPublicSSH().toString('base64')+' nova-android'};
}

function configure({username,port,fingerprint}) {
  if(typeof username!=='string' || !username.trim() || !Number.isInteger(port) || port<1 || port>65535 ||
     !/^SHA256:[A-Za-z0-9+/]{43}$/.test(fingerprint)) throw failure('INVALID_PROFILE');
  const pub = provision();
  const temp = profile+'.'+crypto.randomUUID();
  fs.writeFileSync(temp,JSON.stringify({username,port,fingerprint}),{mode:0o600,flag:'wx'});
  fs.renameSync(temp,profile);
  return pub;
}

async function connect() {
  if(!fs.existsSync(profile)) throw failure('NOT_CONFIGURED');
  const {username,port,fingerprint} = JSON.parse(fs.readFileSync(profile));
  const c = new Client();
  let rejected = false;
  c.on('error',()=>{}); // surfaced by ready or the active channel
  const ready = once(c,'ready');
  try {
    c.connect({host:'127.0.0.1',username,port,privateKey:fs.readFileSync(identity),
      keepaliveInterval:12000,algorithms:{serverHostKey:['ssh-ed25519']},
      hostVerifier:key=>{
        rejected = 'SHA256:'+crypto.createHash('sha256').update(key).digest('base64url')
          .replaceAll('-','+').replaceAll('_','/') !== fingerprint;
        return !rejected;
      }});
    await ready;
    return c;
  } catch(e) {
    c.destroy();
    if(rejected) throw failure('HOST_KEY_MISMATCH');
    if(e.level==='client-authentication') throw failure('AUTH_FAILED');
    throw e;
  }
}

async function run(c, command, {pty,stdin,stream=false}={}) {
  const opt = pty ? {pty:{term:process.env.TERM||'xterm',rows:process.stdout.rows||24,cols:process.stdout.columns||80}} : {};
  const ch = await promisify(c.exec.bind(c))(command,opt);
  const out=[],err=[];
  const resize = () => ch.setWindow(process.stdout.rows||24,process.stdout.columns||80,0,0);
  const closed = once(ch,'close');
  if(stream) {
    ch.pipe(process.stdout,{end:false});ch.stderr.pipe(process.stderr,{end:false});
    if(pty)process.stdout.on('resize',resize);
    process.stdin.pipe(ch);
  } else {
    ch.on('data',b=>out.push(b));ch.stderr.on('data',b=>err.push(b));
    ch.end(stdin??'');
  }
  try {
    // ssh2 repeats the exit tuple on close after stdout drains. A fast
    // command can emit exit before the promise continuation attaches.
    const [code,signal]=await closed;
    if(code==null && !signal) throw failure('COMMAND_OUTCOME_UNKNOWN');
    return {exit_code:code??null,signal:signal??null,stdout:Buffer.concat(out).toString(),stderr:Buffer.concat(err).toString()};
  } finally {
    process.stdout.off('resize',resize);
    if(stream){process.stdin.unpipe(ch);process.stdin.pause();}
  }
}

async function runWithAndroidTcp(c, command, opts) {
  const net = require('node:net');
  const sockets = new Set();
  const onConnection = (info, accept, reject) => {
    if (info.destPort !== 8765) { reject(); return; }
    const channel = accept();
    const socket = net.connect(8765, '127.0.0.1');
    sockets.add(socket);
    socket.on('error', () => channel.destroy());
    channel.on('error', () => socket.destroy());
    socket.on('close', () => { sockets.delete(socket); channel.destroy(); });
    channel.on('close', () => socket.destroy());
    channel.pipe(socket).pipe(channel);
  };
  c.on('tcp connection', onConnection);
  try {
    await promisify(c.forwardIn.bind(c))('127.0.0.1', 8765);
    try { return await run(c, command, opts); }
    finally { await promisify(c.unforwardIn.bind(c))('127.0.0.1', 8765); }
  } finally {
    c.off('tcp connection', onConnection);
    for (const socket of sockets) socket.destroy();
  }
}

// A private per-request UNIX socket avoids creating a guest TCP listening
// port (which Android Terminal would advertise for host forwarding).
const shellQuote = value => "'" + String(value).replaceAll("'", "'\\''") + "'";
async function runWithAndroid(c, command, opts) {
  const net=require('node:net');
  const prepared=await run(c,'mktemp -d /tmp/nova-android.XXXXXXXX');
  if(prepared.exit_code!==0)throw failure('GUEST_SOCKET_SETUP_FAILED');
  const dir=prepared.stdout.trim();
  const socketPath=dir+'/android.sock';
  const sockets=new Set();
  const onConnection=(info,accept,reject)=>{
    if(info.socketPath!==socketPath){reject();return;}
    const channel=accept(),socket=net.connect(8765,'127.0.0.1');
    sockets.add(socket);
    socket.on('error',()=>channel.destroy());
    channel.on('error',()=>socket.destroy());
    socket.on('close',()=>{sockets.delete(socket);channel.destroy();});
    channel.on('close',()=>socket.destroy());
    channel.pipe(socket).pipe(channel);
  };
  c.on('unix connection',onConnection);
  let forwarded=false;
  try {
    await promisify(c.openssh_forwardInStreamLocal.bind(c))(socketPath);
    forwarded=true;
    return await run(c,'export NOVA_ANDROID_SOCKET='+shellQuote(socketPath)+';\n'+command,opts);
  } finally {
    c.off('unix connection',onConnection);
    for(const socket of sockets)socket.destroy();
    if(forwarded)await promisify(c.openssh_unforwardInStreamLocal.bind(c))(socketPath).catch(()=>{});
    await run(c,'rm -f -- '+shellQuote(socketPath)+'; rmdir -- '+shellQuote(dir)).catch(()=>{});
  }
}

async function transfer(c,op,local,remote) {
  const s = await promisify(c.sftp.bind(c))();
  const hash = crypto.createHash('sha256');
  // SFTP v3 rename on OpenSSH uses link(2), unsupported on Android's shared
  // VirtioFS. Reserve the final name exclusively and remove only our own partial.
  const tmp = op==='put'?remote:local+'.nova-'+crypto.randomUUID();
  let created=false;
  try {
    const src = op==='put'?fs.createReadStream(local):s.createReadStream(remote);
    const dst = op==='put'?s.createWriteStream(tmp,{flags:'wx',mode:0o600}):fs.createWriteStream(tmp,{flags:'wx',mode:0o600});
    dst.once('open',()=>{created=true;});
    let bytes=0;
    src.on('data',chunk=>{hash.update(chunk);bytes+=chunk.length;});
    await pipeline(src,dst);
    if(op==='get'){fs.copyFileSync(tmp,local,fs.constants.COPYFILE_EXCL);fs.unlinkSync(tmp);}
    return {bytes,sha256:hash.digest('hex')};
  } catch(e) {
    if(op==='put'){
      if(created)await promisify(s.unlink.bind(s))(tmp).catch(()=>{});
    } else fs.rmSync(tmp,{force:true});
    throw e;
  } finally {s.end();}
}

async function exercise(c) {
  const ch=await promisify(c.exec.bind(c))('stty size; read x; stty size; echo "LINE:$x"',{pty:{rows:25,cols:83}});
  let data='';
  const closed=once(ch,'close');
  const first=once(ch,'data');
  ch.on('data',b=>{data+=b;});
  await first;
  ch.setWindow(39,106,0,0);
  ch.write('NOVA-PTY\n');
  await closed;
  const commands=await Promise.all([0,1,2,3].map(i=>run(c,'printf '+i)));
  return {pty:/25 83/.test(data)&&/39 106/.test(data)&&data.includes('LINE:NOVA-PTY'),
          concurrent:commands.every((r,i)=>r.stdout===String(i)&&r.exit_code===0)};
}

async function perform(p,stream=false,wake) {
  if(p.action==='identity')return provision();
  if(p.action==='configure')return configure(p);
  const start=performance.now();
  let c;
  let windowMs=Number(p.wait_ms||0);
  for(let delay=200;;delay=Math.min(2500,delay*2)){
    try{c=await connect();break;}
    catch(e){
      if(!['ECONNREFUSED','ECONNRESET','ETIMEDOUT','EPIPE'].includes(e.code))throw e;
      if(wake){
        const requested=await wake();
        wake=null;
        if(requested)windowMs=Math.max(windowMs,Number(process.env.NOVA_VM_WAIT_MS||60000));
      }
      if(performance.now()-start+delay>windowMs)throw e;
      await sleep(delay);
    }
  }
  try{
    if(p.action==='probe')return await run(c,'id -un; uname -m; cat /proc/sys/kernel/random/boot_id; systemctl is-active nova-debian-bridge.service');
    if(p.action==='exercise')return await exercise(c);
    if(['put','get'].includes(p.action))return await transfer(c,p.action,p.local,p.remote);
    if(p.action==='exec-android')return await runWithAndroid(c,p.command,{stream,stdin:p.stdin});
    if(p.action==='exec-android-tcp')return await runWithAndroidTcp(c,p.command,{stream,stdin:p.stdin});
    if(p.action==='exec'||p.action==='pty')return await run(c,p.command,{stream,pty:p.action==='pty',stdin:p.stdin});
    throw failure('UNKNOWN_ACTION');
  } finally {c.end();}
}
module.exports={perform};
