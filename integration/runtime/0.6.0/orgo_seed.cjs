// Forward the new tenant's isolated credentials by stdin to the existing product seed command.
const {spawnSync}=require('node:child_process');
const fs=require('node:fs');
const input=JSON.parse(fs.readFileSync(0,'utf8'));
if(!/^ksm-[a-z-]+-050$/.test(input.slug)||input.email!=='ksm-operator@example.test'||typeof input.password!=='string'||input.password.length<12||input.password.length>200) throw Error('Invalid synthetic seed input');
const r=spawnSync('npm',['run','db:seed'],{env:{...process.env,ORGO_ORGANIZATION:input.slug,ORGO_ORGANIZATION_NAME:'KSM simulation | '+input.slug,ORGO_ADMIN_EMAIL:input.email,ORGO_ADMIN_PASSWORD:input.password},stdio:['ignore','inherit','inherit']});
if(r.error) throw r.error;
process.exitCode=r.status??1;
