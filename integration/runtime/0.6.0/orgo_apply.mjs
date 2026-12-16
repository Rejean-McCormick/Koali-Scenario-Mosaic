import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
const [lib,planPath,receiptPath,base,orgId]=process.argv.slice(2);
const plan=JSON.parse(fs.readFileSync(planPath,'utf8'));
const {OrgoClient,applyScenario,validateScenario}=await import(pathToFileURL(lib).href);
const secret=process.env.KSM_PASSWORD;
const email='ksm-operator@example.test';
const root=new URL(base+'/');
if(root.protocol!=='http:'||root.hostname!=='127.0.0.1'||root.pathname!=='/api/v3/') throw Error('Loopback API required');
const check=(ok,msg)=>{if(!ok) throw Error(msg)};
function write(p,d){fs.writeFileSync(p+'.tmp',JSON.stringify(d,null,2)+'\n');fs.renameSync(p+'.tmp',p)}
const allowed=async (url,opts={})=>{
 const u=new URL(url);check(u.origin===root.origin&&u.pathname.startsWith(root.pathname),'API scope violation');
 const path=u.pathname.slice(root.pathname.length);const method=opts.method||'GET';
 check((method==='GET'&&/^(auth\/me|organizations|cases|tasks|signals\/[0-9a-f-]+)$/.test(path))||
 (method==='POST'&&/^(auth\/login|auth\/logout|workflows\/ksm_[a-z0-9_]+\/versions|signals)$/.test(path)), 'Forbidden API operation: '+method+' '+path);
 return fetch(u,{...opts,redirect:'error',signal:AbortSignal.timeout(30000)});
};
const client=new OrgoClient({baseUrl:base,organization:plan.slug,email,password:secret,fetchImpl:allowed});
await client.login();
try{
 const ctx=await client.request('auth/me');const orgs=await client.request('organizations');
 check(ctx.organizationId===orgId&&Array.isArray(orgs)&&orgs.length===1&&orgs[0].id===orgId&&orgs[0].slug===plan.slug,'Wrong Orgo tenant');
 let rec=fs.existsSync(receiptPath)?JSON.parse(fs.readFileSync(receiptPath,'utf8')):{world:plan.key,organization_id:orgId,organization:plan.slug,checkpoints:{}};
 check(rec.world===plan.key&&rec.organization_id===orgId,'Wrong receipt owner');
 async function items(name,q={}){const r=await client.request(name+'?'+new URLSearchParams({limit:'100',offset:'0',...q}));check(Array.isArray(r.items)&&r.total===r.items.length,'Unexpected pagination');return r.items}
 async function verify(cp){
  const rows=(await items('cases',{search:cp.title})).filter(r=>r.title===cp.title&&r.metadata?.scenario_topic_ref===cp.topic);
  check(rows.length===1,'Expected exactly one persisted Case '+cp.topic);
  const c=rows[0];const meta=c.metadata;
  check(c.organization_id===orgId&&meta.synthetic===true&&meta.review_only===true&&meta.world_key===plan.key,'Wrong Case scope');
  const ts=await items('tasks',{case_id:c.case_id});
  check(ts.length===cp.steps.length&&ts.every(t=>t.organization_id===orgId&&t.case_id===c.case_id&&t.metadata?.synthetic===true&&t.metadata?.review_only===true&&t.metadata?.scenario_topic_ref===cp.topic),'Wrong Task scope/count');
  check(JSON.stringify(ts.map(t=>t.metadata.step_ref).sort())===JSON.stringify([...cp.steps].sort()),'Wrong review steps');
  return {case_id:c.case_id,case_status:c.status,tasks:ts.map(t=>({id:t.task_id,step:t.metadata.step_ref,title:t.title,status:t.status}))};
 }
 for(const cp of plan.checkpoints){
  const bytes=fs.readFileSync(cp.path);check(createHash('sha256').update(bytes).digest('hex')===cp.sha256,'Scenario changed');
  const d=JSON.parse(bytes);check(validateScenario(d).ok,'Native validation failed');
  let old=rec.checkpoints[cp.checkpoint];
  if(old?.signal_id){
   const s=await client.request('signals/'+old.signal_id);check(s.status==='PROCESSED','Prior signal not yet PROCESSED');
  }else{
   // Stable native idempotency keys; do not duplicate a completed checkpoint.
   d.operations[2].timeout_seconds=180;
   const r=await applyScenario(d,{baseUrl:base,token:client.token},{apply:true,fetchImpl:allowed});
   const sig=r.refs['signal.main']?.id;
   check(typeof sig==='string','No native signal ID');
   rec.checkpoints[cp.checkpoint]={signal_id:sig};write(receiptPath,rec);old=rec.checkpoints[cp.checkpoint];
   check(r.results[2]?.status!=='pending_worker'&&r.results[2]?.data?.status==='PROCESSED','Signal '+sig+' waiting for worker; resume without reinjection');
  }
  const actual=await verify(cp);
  const signal=await client.request('signals/'+old.signal_id);
  check(signal.status==='PROCESSED'&&signal.organization_id===orgId&&signal.case_id===actual.case_id&&signal.external_reference===cp.topic+':0.5.0','Signal/Case linkage mismatch');
  if(old.case_id) check(old.case_id===actual.case_id,'Case id changed');
  rec.checkpoints[cp.checkpoint]={...old,...actual};write(receiptPath,rec);
  console.log('PASS '+plan.key+'/'+cp.checkpoint+' | '+actual.tasks.length+' persisted review tasks');
 }
 const cases=await items('cases'),tasks=await items('tasks');
 const ck=Object.values(rec.checkpoints);
 check(cases.length===plan.checkpoints.length&&tasks.length===plan.checkpoints.reduce((s,c)=>s+c.steps.length,0)&&ck.length===plan.checkpoints.length,'Tenant contains unexpected work');
 check(cases.every(c=>ck.some(x=>x.case_id===c.case_id))&&tasks.every(t=>ck.some(x=>x.tasks.some(y=>y.id===t.task_id))),'Unexpected work IDs');
 rec.verified_at=new Date().toISOString();write(receiptPath,rec);
}finally{await client.request('auth/logout','POST').catch(()=>{});}
