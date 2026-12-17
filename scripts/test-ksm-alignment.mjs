import assert from 'node:assert/strict';
import fs from 'node:fs';
import {validateAlignment,auditURL} from '../src/lib/ksm-scenario-alignment.mjs';
import {renderWorldDetail,readLocalEvidence,resolveWorldImage} from '../src/lib/ksm-world-detail.mjs';
const json=p=>JSON.parse(fs.readFileSync('src/data/'+p+'.json','utf8').replace(/^\uFEFF/,''));
const alignment=json('ksm-scenario-alignment.v1'),worlds=json('mosaic-worlds.v1'),details=json('ksm-world-detail.v1'),focus=json('ksm-audit-focus.v1');
assert(validateAlignment(alignment,worlds,details,focus));
for(const modify of [
 a=>a.worlds[0].relations[0].ref='foreign',
 a=>a.architecture.owner_commit='0'.repeat(40),
 a=>a.worlds[0].relations[5].scope='ksm_return',
 a=>a.worlds[1].world_key=a.worlds[0].world_key,
 a=>a.worlds[0].tasks++,
 a=>a.links.audit='https://example.com/',
 a=>a.worlds[0].apps.pop()
]){
 const bad=structuredClone(alignment);modify(bad);assert.throws(()=>validateAlignment(bad,worlds,details,focus));
}
let links=0;
for(const world of worlds)for(const locale of ['fr','en']){
 const detail=details.worlds.find(d=>d.world_key===world.world_key),a=alignment.worlds.find(x=>x.world_key===world.world_key);
 const image=resolveWorldImage(process.cwd(),world);
 const html=renderWorldDetail({world,worlds,detail,focus,image,evidence:{mode:'public'},locale,alignment});
 assert(!html.includes('127.0.0.1')&&!html.includes('localhost:')&&!html.includes('campaign-report')&&!html.includes('1415 événements'));
 assert(html.includes('kw-align-apps')&&html.includes('ksm-world='+world.world_key));
 for(const r of a.relations){
   const u=new URL(auditURL(alignment,world.world_key,locale,r,false));
   assert.equal(u.searchParams.get('ksm-ref'),r.ref);assert.equal(u.searchParams.get('ksm-kind'),r.kind);
   assert(html.includes(u.href.replace(/&/g,'&amp;')));links++;
 }
 for(const app of a.apps)assert(html.includes('app='+app.slug));
 const ev=readLocalEvidence(process.cwd(),details,world.world_key,true,'localhost');
 const local=renderWorldDetail({world,worlds,detail,focus,image,evidence:ev,locale,alignment});
 assert(local.includes('http://127.0.0.1:4330/')&&local.includes(alignment.links.audit));
}
console.log('PASS 26 FR/EN pages, '+links+' exact relation deep links, app links, private/public isolation, 7 invalid alignments rejected.');
