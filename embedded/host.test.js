const test=require("node:test");
const assert=require("node:assert/strict");
const fs=require("node:fs");
const path=require("node:path");
const os=require("node:os");
const {spawnSync}=require("node:child_process");

test("timestamped device authorization is passed to the parent, absent from status",t=>{
  const home=fs.mkdtempSync(path.join(os.tmpdir(),"nova-host-"));
  t.after(()=>fs.rmSync(home,{recursive:true,force:true}));
  const example="https://mcp.desktopcommander.app/example?test=fixture";
  // Android starts the remote CLI itself. Only its stdio worker and descendants
  // inherit DC_REMOTE_DEVICE, including a test launched from an RDC session.
  const env={...process.env,HOME:home};
  delete env.DC_REMOTE_DEVICE;
  const result=spawnSync(process.execPath,["-e",[
    'require("./host.cjs");',
    'console.log("[01:23:45]    1. Verify this device in your browser:");',
    'console.log("[01:23:45]     "+process.argv[3]);'
  ].join("\n"),"nova","remote",example],{cwd:__dirname,env,encoding:"utf8"});
  assert.equal(result.status,0);
  assert.ok(result.stdout.split("\n").includes(example));
  assert.deepEqual(JSON.parse(fs.readFileSync(path.join(home,".nova-rdc-state"))),{step:"link_sent"});
});

test("remote stdio starts in persistent HOME without overriding nested commands",t=>{
  const home=fs.mkdtempSync(path.join(os.tmpdir(),"nova-cwd-"));
  t.after(()=>fs.rmSync(home,{recursive:true,force:true}));
  for(const [script,expected] of [
    ["/payload/node_modules/@wonderwhy-er/desktop-commander/dist/index.js",home],
    ["/some/project/index.js",__dirname]
  ]){
    const r=spawnSync(process.execPath,["-e",'require("./host.cjs");console.log(process.cwd())',script],
      {cwd:__dirname,env:{...process.env,HOME:home,DC_REMOTE_DEVICE:"true"},encoding:"utf8"});
    assert.equal(r.status,0,r.stderr);
    assert.equal(r.stdout.trim(),expected);
  }
});

test("a nested command with a remote argument cannot overwrite device state",t=>{
  const home=fs.mkdtempSync(path.join(os.tmpdir(),"nova-child-"));
  t.after(()=>fs.rmSync(home,{recursive:true,force:true}));
  const file=path.join(home,".nova-rdc-state");
  fs.writeFileSync(file,JSON.stringify({step:"connected"}));
  const r=spawnSync(process.execPath,["-e",'require("./host.cjs");console.log("Requesting device code")',"child","remote"],
    {cwd:__dirname,env:{...process.env,HOME:home,DC_REMOTE_DEVICE:"true"},encoding:"utf8"});
  assert.equal(r.status,0,r.stderr);
  assert.deepEqual(JSON.parse(fs.readFileSync(file)),{step:"connected"});
});

test('worker reports running child count and clears it on exit',t=>{
  const home=fs.mkdtempSync(path.join(os.tmpdir(),'nova-work-'));
  t.after(()=>fs.rmSync(home,{recursive:true,force:true}));
  const r=spawnSync(process.execPath,['-e',[
    'require("./host.cjs");',
    'const cp=require("node:child_process"),fs=require("node:fs"),a=require("node:assert/strict");',
    'const state=()=>JSON.parse(fs.readFileSync(process.env.HOME+"/.nova-rdc-work"));',
    'const p=cp.spawn(process.execPath,["-e","setTimeout(()=>{},150)"]);',
    'a.equal(state().active,1);p.on("close",()=>{a.equal(state().active,0);console.log("WORK_COUNT_OK")});'
  ].join('\n'),'/payload/node_modules/@wonderwhy-er/desktop-commander/dist/index.js'],
    {cwd:__dirname,env:{...process.env,HOME:home,DC_REMOTE_DEVICE:'true'},encoding:'utf8'});
  assert.equal(r.status,0,r.stderr);assert.match(r.stdout,/WORK_COUNT_OK/);
});
