/**
 * Run from the linked POCO device via start_process. Leave the report at the
 * caller's requested new path for read_file, remove only our own staging data.
 */
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { execFileSync } = require('node:child_process');
const { createRequire } = require('node:module');

const cli = process.env.POCO || process.env.NOVA;
const run = (...args) => execFileSync(process.execPath, args, {encoding:'utf8', input:''}).trim();
const poco = (...args) => run(cli, ...args);
const call = (...args) => JSON.parse(poco(...args));
const hash = data => crypto.createHash('sha256').update(data).digest('hex');

async function main(output) {
  assert(cli && output, 'Run node device_hosted.cjs NEW_REPORT.pdf on POCO');
  const {PDFDocument} = createRequire(cli)('pdf-lib');
  const core = call('android','core');
  const catalog = call('android','capability','{"op":"catalog"}');
  assert.equal(core.listener.state,'RUNNING');
  assert.equal(core.version,catalog.version);
  assert(catalog.operations.includes('computing'));
  assert.equal(call('node').uid,process.getuid());
  const shell = run(process.env.POCO_TERMINAL || process.env.NOVA_TERMINAL,'-c','id -u');
  assert.equal(shell,'2000');
  const source = JSON.stringify({version:core.version,operations:catalog.operations});
  const work = fs.mkdtempSync(path.join(process.env.HOME,'poco-hosted-'));
  const guest = poco('exec','mktemp -d /tmp/poco-catalog.XXXXXXXX');
  assert.match(guest,/^\/tmp\/poco-catalog\.[a-zA-Z0-9]{8}$/);
  const input = path.join(work,'source.json');
  const result = path.join(work,'result.json');
  try {
    fs.writeFileSync(input,source,{flag:'wx'});
    assert.equal(call('put',input,guest+'/source.json').sha256,hash(source));
    // Process the live catalog inside Debian, staging the exact input in Git.
    const digest = poco('exec',[
      'set -eu', 'cd '+guest, 'git init -q', 'git add source.json',
      "git show :source.json | python3 -c '",
      'import sys, json, hashlib, platform',
      'raw = sys.stdin.buffer.read()',
      'ops = json.loads(raw)["operations"]',
      'summary = dict(arch=platform.machine(), operations=len(set(ops)),',
      '               input_hash=hashlib.sha256(raw).hexdigest())',
      'print(json.dumps(summary))',
      "' >result.json", 'sha256sum result.json'
    ].join('\n')).split(' ')[0];
    assert.equal(call('get',result,guest+'/result.json').sha256,digest);
    const bytes = fs.readFileSync(result);
    assert.equal(hash(bytes),digest);
    const summary = JSON.parse(bytes);
    assert.equal(summary.input_hash,hash(source));
    assert.equal(summary.operations,catalog.operations.length);
    const doc = await PDFDocument.create();
    const page = doc.addPage();
    const lines = [
      'POCO '+core.version, 'Android shell UID '+shell,
      'Debian '+summary.arch, 'Native operations '+summary.operations,
      'Input SHA-256',summary.input_hash
    ];
    lines.forEach((line,i)=>page.drawText(line,{x:50,y:760-i*32,size:i===0?22:12}));
    fs.writeFileSync(output,await doc.save(),{flag:'wx'});
    console.log(JSON.stringify({...summary,version:core.version,pdf:hash(fs.readFileSync(output))}));
  } finally {
    fs.rmSync(work,{recursive:true,force:true});
    poco('exec','rm -rf -- '+guest);
  }
}
main(process.argv[2]).catch(error=>{console.error(error.message);process.exitCode=1;});
