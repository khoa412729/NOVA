"use strict";
// Keep typed values out of journals and process arguments. This local key is
// independent of transport authentication. It stays in private runtime storage.
const crypto=require("node:crypto"),fs=require("node:fs"),path=require("node:path");
const keyFile=path.join(__dirname,".nova-checkpoint.key");
const {operation,context,value}=JSON.parse(fs.readFileSync(0,"utf8"));
if(operation==="seal"&&!fs.existsSync(keyFile)){
 try{
  const fd=fs.openSync(keyFile,"wx",0o600);
  try {fs.writeFileSync(fd,crypto.randomBytes(32));fs.fsyncSync(fd)}finally{fs.closeSync(fd)}
 }catch(e){if(e.code!=="EEXIST")throw e}
}
const key=fs.readFileSync(keyFile);
const aad=Buffer.from(context);
if(operation==="seal"){
 const iv=crypto.randomBytes(12);
 const cipher=crypto.createCipheriv("aes-256-gcm",key,iv);
 cipher.setAAD(aad);
 const bytes=Buffer.concat([cipher.update(JSON.stringify(value)),cipher.final()]);
 process.stdout.write(JSON.stringify(Buffer.concat([iv,cipher.getAuthTag(),bytes]).toString("base64")));
}else if(operation==="open"){
 const b=Buffer.from(value,"base64");
 const cipher=crypto.createDecipheriv("aes-256-gcm",key,b.subarray(0,12));
 cipher.setAAD(aad);
 cipher.setAuthTag(b.subarray(12,28));
 const plain=Buffer.concat([cipher.update(b.subarray(28)),cipher.final()]);
 process.stdout.write(plain);
}else throw Error("Unknown operation");
