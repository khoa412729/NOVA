'use strict';
// Provide an independently named Android device to the upstream CLI.
const os = require('node:os');
const fs = require('node:fs');
const path = require('node:path');
// The Bionic build's system CA path belongs to its build prefix. Use the
// public roots distributed with Node for this app, retaining TLS verification.
const tls = require('node:tls');
tls.setDefaultCACertificates(tls.getCACertificates('bundled'));
const home = process.env.HOME;
// The upstream stdio server starts in its versioned installation directory.
// Keep user files in persistent HOME. Respect cwd in its child commands.
if(process.env.DC_REMOTE_DEVICE==='true' &&
    process.argv[1]?.endsWith('/@wonderwhy-er/desktop-commander/dist/index.js')) {
  process.chdir(home);
}
os.hostname = () => process.env.NOVA_DEVICE_NAME || 'NOVA';
require('node:module').syncBuiltinESMExports();
process.umask(0o077);
const file = path.join(home,'.nova-rdc-state');
function diagnostic(error) {
  const codes = ['ENOTFOUND','EAI_AGAIN','ENOENT','EACCES','EPERM','ECONNRESET','ECONNREFUSED','ETIMEDOUT',
                 'MODULE_NOT_FOUND','UNABLE_TO_GET_ISSUER_CERT_LOCALLY','UNABLE_TO_VERIFY_LEAF_SIGNATURE',
                 'CERT_HAS_EXPIRED','ERR_DLOPEN_FAILED','ERR_OSSL_EVP_UNSUPPORTED','ERR_SYSTEM_ERROR',
                 'EPIPE','EROFS','SELF_SIGNED_CERT_IN_CHAIN','ERR_INVALID_ARG_TYPE','ERR_ACCESS_DENIED',
                 'Connection closed','fetch failed','No such file','permission denied','not found'];
  const msg=String(error?.cause?.code||error?.code||error?.message||error);
  return codes.find(code=>msg.includes(code))||'UNKNOWN';
}
if(process.argv[2]==='remote' && process.env.DC_REMOTE_DEVICE!=='true') {
  const write=(step,issue)=>{try{fs.writeFileSync(file,JSON.stringify({step,issue}),{mode:0o600});}catch{}};
  write('node');
  let verification=false;
  for (const name of ['log','warn','error']) {
    const log=console[name].bind(console);
    console[name]=(...parts)=>{
      const message=parts.map(String).join(' ');
      for(const [token,key] of [['Starting MCP Device','device'],['Connecting to Local Desktop','stdio'],
          ['Connected to Desktop Commander MCP','local_ready'],['Connecting to Remote MCP','remote'],
          ['Connected to Remote MCP','remote_ready'],['Requesting device code','request_code'],
          ['Device code received','authorization'],['Device verified','verified'],['Status: Online','connected']]){
        if(message.includes(token))write(key);
      }
      if(message.includes('Device startup failed')) {
        let step;
        try{step=JSON.parse(fs.readFileSync(file)).step;}catch{}
        write(step,diagnostic(message));
      }
      // The CLI can decorate its console output. Send the unadorned
      // verification link only through the parent process pipe, never a file.
      if(message.includes('Verify this device in your browser')) verification=true;
      else if(verification && message.includes('https://')) {
        verification=false;
        const uri=new URL(message.slice(message.indexOf('https://')).trim().split(/\s/)[0]);
        if(uri.origin==='https://mcp.desktopcommander.app'){
          fs.writeSync(1,'Verify this device in your browser:\n'+uri.href+'\n');
          write('link_sent');
          return;
        }
      }
      log(...parts);
    };
  }
}
module.exports={diagnostic};
