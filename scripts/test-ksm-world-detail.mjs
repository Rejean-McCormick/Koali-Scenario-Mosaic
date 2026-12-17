import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {validateEditorial,validateReport,resolveWorldImage,imageInventory,readLocalEvidence,renderWorldDetail} from '../src/lib/ksm-world-detail.mjs';
const ROOT=process.cwd(), json=p=>JSON.parse(fs.readFileSync(path.join(ROOT,p),'utf8').replace(/^\uFEFF/,''));
const worlds=json('src/data/mosaic-worlds.v1.json'),details=json('src/data/ksm-world-detail.v1.json'),focus=json('src/data/ksm-audit-focus.v1.json');
assert(validateEditorial(worlds,details,focus));
const makeReport=()=>{
  let events=0;
  const output=details.worlds.map(d=>{
    let count=0;let first=true;
    const checkpoints=d.checkpoints.map(c=>({checkpoint:c.key,case_status:'resolved',tasks:c.tasks.map(t=>{
      const planned=first;first=false;
      const transitions=[['PENDING','IN_PROGRESS'],['IN_PROGRESS','ESCALATED']];
      if(planned)for(let i=0;i<52;i++)transitions.push(['ESCALATED','IN_PROGRESS'],['IN_PROGRESS','ESCALATED']);
      transitions.push(['ESCALATED','COMPLETED']);count+=transitions.length;
      return {step:t.step,status:'COMPLETED',event_count:transitions.length,transitions,planned_detour:planned,detour_observed:false,detour_not_observed_with_escalation:planned};
    })}));
    events+=count;return {world:d.world_key,checkpoints,publication_count:count};
  });
  return {classification:'synthetic_demo_fixture',universe:'koali-scenario-mosaic',campaign_version:'0.10.1',captured_at:'2026-12-17T16:04:05Z',all_task_events_verified:true,worlds:output,totals:{worlds:13,checkpoints:70,tasks:153,verified_native_events:events,detours_expected:13,detours_observed:0,detours_not_observed_with_escalation:13},all_planned_detours_observed:false};
};
const report=makeReport();assert(validateReport(report,details).events===report.totals.verified_native_events);
for(const alter of [
 r=>r.universe='fakeplant',r=>r.all_task_events_verified=false,r=>r.worlds[0].checkpoints[0].tasks[0].transitions.pop(),r=>r.worlds[0].checkpoints[0].tasks[0].step='foreign',r=>r.totals.verified_native_events++,r=>r.worlds[0].checkpoints[0].case_status='open',r=>r.worlds[0].checkpoints[0].tasks[0].transitions[0][1]='FAILED'
]){const bad=structuredClone(report);alter(bad);assert.throws(()=>validateReport(bad,details));}
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'ksm-detail-test-'));
try{
  const reportDir=path.join(dir,'integration/runtime/0.10.0/data');fs.mkdirSync(reportDir,{recursive:true});fs.writeFileSync(path.join(reportDir,'campaign-report.json'),JSON.stringify(report));
  fs.mkdirSync(path.join(dir,'public/worlds/images'),{recursive:true});
  for(const w of worlds)fs.writeFileSync(path.join(dir,'public/worlds/images',w.world_key+'.png'),'TEST FIXTURE ONLY');
  const img=imageInventory(dir,worlds);assert(Object.values(img).every(x=>x.src&&x.method==='key'));
  fs.mkdirSync(path.join(dir,'public/scenarios/images'),{recursive:true});fs.writeFileSync(path.join(dir,'public/scenarios/images/SCN-001.png'),'ARCHIVED');
  assert(!resolveWorldImage(dir,{world_key:'ksm-foreign',order:1}).src);
  assert(!resolveWorldImage(dir,{world_key:'ksm-foreign',order:1,image:'/../secret.png'}).src);
  const bindingDir=path.join(dir,'integration/runtime/0.7.0/data');
  fs.mkdirSync(bindingDir,{recursive:true});
  let serial=0;
  const id=()=> '00000000-0000-4000-8000-'+String(++serial).padStart(12,'0');
  const bindings={universe:'koali-scenario-mosaic',worlds:details.worlds.map(d=>({key:d.world_key,slug:d.world_key+'-050',workflow:{state:'verified'},checkpoints:d.checkpoints.map(c=>({checkpoint:c.key,case_id:id(),topic_id:String(++serial),tasks:c.tasks.map(t=>({step:t.step,id:id()}))}))}))};
  const bindingPath=path.join(bindingDir,'bindings.json');fs.writeFileSync(bindingPath,JSON.stringify(bindings));
  // An explicit, existing public image can override the inferred exact-key path.
  fs.mkdirSync(path.join(dir,'src/data'),{recursive:true});fs.writeFileSync(path.join(dir,'public/worlds/images/custom.jpg'),'TEST');
  const mapFile=path.join(dir,'src/data/ksm-world-images.v1.json');
  fs.writeFileSync(mapFile,JSON.stringify({[worlds[0].world_key]:'/worlds/images/custom.jpg'}));
  assert.equal(resolveWorldImage(dir,worlds[0]).src,'/worlds/images/custom.jpg');fs.unlinkSync(mapFile);
  fs.writeFileSync(path.join(dir,'public/worlds/images',worlds[0].world_key+'.jpg'),'TEST');
  assert.equal(resolveWorldImage(dir,worlds[0]).method,'ambiguous');fs.unlinkSync(path.join(dir,'public/worlds/images',worlds[0].world_key+'.jpg'));
  let pages=0;
  for(const locale of ['fr','en'])for(const world of worlds){
    const detail=details.worlds.find(x=>x.world_key===world.world_key);
    const secret=readLocalEvidence(dir,details,world.world_key,false,'localhost');assert.deepEqual(secret,{mode:'public'});
    assert.deepEqual(readLocalEvidence(dir,details,world.world_key,true,'example.test'),{mode:'public'});
    const publicHtml=renderWorldDetail({world,worlds,detail,focus,image:img[world.world_key],evidence:secret,locale});
    assert(!publicHtml.includes('127.0.0.1')&&!publicHtml.includes('4329')&&!publicHtml.includes('campaign-report')&&!publicHtml.includes('Audit local 0.10.1')&&!publicHtml.includes('Native audit 0.10.1'));
    assert(publicHtml.includes(img[world.world_key].src)&&publicHtml.includes('GitHub Audit'));
    assert.equal((publicHtml.match(/data-kw-stage-panel=/g)||[]).length,detail.checkpoints.length);
    const evidence=readLocalEvidence(dir,details,world.world_key,true,'localhost');assert.equal(evidence.mode,'audit');
    const localHtml=renderWorldDetail({world,worlds,detail,focus,image:img[world.world_key],evidence,locale});
    assert(localHtml.includes('4329')&&localHtml.includes('kw-task-done')&&localHtml.includes('kw-history')&&localHtml.includes('21110/cases/')&&localHtml.includes('21131/api/u/koali-scenario-mosaic/'));
    assert.equal((localHtml.match(/kw-task-done/g)||[]).length,detail.checkpoints.reduce((n,c)=>n+c.tasks.length,0));pages++;
  }
  assert(pages===26);
  bindings.worlds[0].checkpoints[0].tasks[0].step='foreign';fs.writeFileSync(bindingPath,JSON.stringify(bindings));
  assert.equal(readLocalEvidence(dir,details,worlds[0].world_key,true,'localhost').links,null);

  console.log('PASS 26 bilingual detail routes; 13 Worlds / 70 stages / 153 tasks; image reuse and private/public isolation; full history >100; 7 malformed reports rejected.');
}finally{fs.rmSync(dir,{recursive:true,force:true});}
const images=imageInventory(ROOT,worlds);
let ok=0;
for(const w of worlds){
  const a=images[w.world_key];console.log(a.src?'IMAGE '+w.world_key+' '+a.src:'WARNING '+w.world_key+' '+a.method+(a.candidates?' '+a.candidates.join(', '):''));
  ok+=Number(!!a.src);
}
console.log('IMAGES '+ok+'/13 (no generated or replaced images)');
const local=path.join(ROOT,'integration/runtime/0.10.0/data/campaign-report.json');
if(fs.existsSync(local)){
  const r=validateReport(json('integration/runtime/0.10.0/data/campaign-report.json'),details);
  console.log('PASS installed local audit: 13 Worlds / 70 resolved stages / 153 tasks / '+r.events+' verified events; '+r.skipped+' planned detours not observed with escalation');
}else console.log('INFO no local final audit file; public editorial mode available');
