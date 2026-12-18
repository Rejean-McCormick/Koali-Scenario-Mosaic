// Server-side presentation only. No owner API calls, mutations or credentials.
import fs from 'node:fs';
import path from 'node:path';
import { auditURL, scopeLabel } from './ksm-scenario-alignment.mjs';

const C = 'koali-scenario-mosaic';
const REPORT = 'integration/runtime/0.10.0/data/campaign-report.json';
const BINDINGS = 'integration/runtime/0.7.0/data/bindings.json';
const uuid = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const worldKey = /^ksm-[a-z0-9-]+$/;
const same = (a,b) => Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&new Set(a).size===a.length&&a.every(x=>b.includes(x));
const require = (test,message) => { if(!test)throw new Error(message); };
const read = (root,name) => JSON.parse(fs.readFileSync(path.join(root,name),'utf8').replace(/^\uFEFF/,''));
const localHosts = new Set(['localhost','127.0.0.1','[::1]','::1']);
export const localMode = (dev,hostname) => dev===true&&localHosts.has(hostname);
const exts = new Set(['.png','.jpg','.jpeg','.webp','.avif']);
function inventory(dir, root=dir, out=[]){
  if(!fs.existsSync(dir))return out;
  for(const e of fs.readdirSync(dir,{withFileTypes:true})){
    const p=path.join(dir,e.name);
    if(e.isDirectory())inventory(p,root,out);
    else if(e.isFile()&&exts.has(path.extname(e.name).toLowerCase()))out.push(path.relative(root,p).split(path.sep).join('/'));
  }
  return out;
}
function localImage(root, candidate){
  if(typeof candidate!=='string'||!candidate.startsWith('/')||candidate.startsWith('//')||/[?#\\]/.test(candidate))return null;
  try{
    const rel=decodeURIComponent(candidate.slice(1));
    if(rel.split('/').some(x=>!x||x==='.'||x==='..')||!exts.has(path.extname(rel).toLowerCase()))return null;
    const pub=fs.realpathSync(path.join(root,'public')), file=fs.realpathSync(path.join(pub,rel));
    if(!file.startsWith(pub+path.sep)||!fs.statSync(file).isFile())return null;
    return '/'+rel.split('/').map(encodeURIComponent).join('/');
  }catch{return null;}
}
export function resolveWorldImage(root,world,files=inventory(path.join(root,'public'))){
  require(worldKey.test(world.world_key),'Invalid World key');
  let override;
  try{ override=read(root,'src/data/ksm-world-images.v1.json')[world.world_key]; }catch{}
  const explicit=[override,world.image,world.image?.src,world.image?.url,world.imageSrc,world.image_src,world.imageUrl,world.image_url,world.image_path,world.cover,world.cover?.src,world.thumbnail,world.thumbnail?.src].filter(x=>typeof x==='string');
  for(const candidate of explicit){const img=localImage(root,candidate.startsWith('/')?candidate:'/'+candidate);if(img)return {src:img,method:'explicit'};}
  // Exact key, optionally prefixed by its order or suffixed by an image width.
  // Never select an archived SCN image by number, or a fuzzy textual match.
  const order=String(world.order).padStart(2,'0'), choices=[];
  for(const f of files){
    const ext=path.extname(f);let stem=path.basename(f,ext).toLowerCase();
    stem=stem.replace(new RegExp('^'+order+'[-_]'),'');
    const width=stem.match(/[-_](418|627|836|1024|1254|1536|2048)$/);
    if(width)stem=stem.slice(0,-width[0].length);
    const score=stem===world.world_key?100:stem===world.world_key.slice(4)?70:-1;
    if(score<0)continue;
    const resolved=localImage(root,'/'+f);if(!resolved)continue;
    const dirBonus=/^(worlds|scenarios)\/(images\/)?/i.test(f)?10:0;
    choices.push({src:resolved,score:score+dirBonus+(width?Number(width[1])/10000:5)});
  }
  choices.sort((a,b)=>b.score-a.score||a.src.localeCompare(b.src));
  if(!choices.length)return {src:null,method:'missing'};
  if(choices.length>1&&choices[0].score===choices[1].score)return {src:null,method:'ambiguous',candidates:choices.filter(x=>x.score===choices[0].score).map(x=>x.src)};
  return {src:choices[0].src,method:'key'};
}
export function imageInventory(root,worlds){
  const files=inventory(path.join(root,'public'));
  return Object.fromEntries(worlds.map(w=>[w.world_key,resolveWorldImage(root,w,files)]));
}

export function validateEditorial(worlds,details,focus){
  require(details.format==='ksm.world.detail.v1'&&details.classification==='synthetic_editorial','Detail format');
  require(worlds.length===13&&same(worlds.map(w=>w.world_key),details.worlds.map(w=>w.world_key)),'World identities differ');
  let cps=0,tasks=0;const steps=new Set();
  for(const detail of details.worlds){
    require(worldKey.test(detail.world_key)&&detail.checkpoints.length>=5,'World/steps invalid');
    for(const name of ['benefit','knowledge','participants'])require(detail[name]?.fr&&detail[name]?.en,'Missing context translation');
    for(const [i,c] of detail.checkpoints.entries()){
      cps++; require(c.key==='T'+i&&c.title.fr&&c.title.en&&c.description.fr&&c.description.en,'Checkpoint missing');
      for(const t of c.tasks){
        tasks++;require(t.step.startsWith(detail.world_key+'-'+c.key.toLowerCase()+'-task-')&&!steps.has(t.step)&&t.title.fr&&t.title.en,'Task identity/translation');
        steps.add(t.step);
      }
    }
  }
  require(cps===70&&tasks===153,'Editorial perimeter differs');
  require(focus.format==='koa.graph.focus.public.v1'&&/^[a-f0-9]{40}$/.test(focus.owner_commit)&&focus.paths.map(p=>p.id).join(',')==='decision,knowledge,publication','Focus provenance/paths');
  for(const p of focus.paths){
    const ids=p.spine.map(n=>n.id);
    require(new Set(ids).size===ids.length&&p.spine_links.length===ids.length-1,'Focus graph topology');
    p.spine_links.forEach((e,i)=>require(e.from===ids[i]&&e.to===ids[i+1]&&e.evidence?.repo&&e.evidence?.path,'Focus edge integrity'));
  }
  return true;
}

const transitions={
 PENDING:['IN_PROGRESS'],IN_PROGRESS:['ESCALATED','ON_HOLD','COMPLETED'],
 ESCALATED:['IN_PROGRESS','COMPLETED'],ON_HOLD:['IN_PROGRESS'],COMPLETED:[]
};
export function validateReport(report,details){
  require(report.classification==='synthetic_demo_fixture'&&report.universe===C&&report.campaign_version==='0.10.1'&&report.all_task_events_verified===true,'Report identity/status');
  require(Number.isFinite(Date.parse(report.captured_at))&&same(report.worlds.map(w=>w.world),details.worlds.map(w=>w.world_key)),'Report date/Worlds differ');
  let checkpoints=0,tasks=0,events=0,expected=0,observed=0,skipped=0;
  const worlds={};
  for(const d of details.worlds){
    const w=report.worlds.find(x=>x.world===d.world_key);
    require(same(w.checkpoints.map(c=>c.checkpoint),d.checkpoints.map(c=>c.key)),'Report checkpoint scope');
    let count=0;const by={};
    for(const c of d.checkpoints){
      const rc=w.checkpoints.find(x=>x.checkpoint===c.key);checkpoints++;
      require(rc.case_status==='resolved'&&same(rc.tasks.map(t=>t.step),c.tasks.map(t=>t.step)),'Report task scope');
      const data={};
      for(const t of rc.tasks){
        tasks++;require(t.status==='COMPLETED'&&Array.isArray(t.transitions)&&t.event_count===t.transitions.length&&t.event_count>=2,'Incomplete report task');
        let status='PENDING';
        for(const edge of t.transitions){require(Array.isArray(edge)&&edge.length===2&&edge[0]===status&&transitions[status]?.includes(edge[1]),'Invalid native transition chain');status=edge[1];}
        require(status==='COMPLETED','Nonterminal history');
        const hasHold=t.transitions.some(e=>e[0]==='IN_PROGRESS'&&e[1]==='ON_HOLD')&&t.transitions.some(e=>e[0]==='ON_HOLD'&&e[1]==='IN_PROGRESS');
        const hasEsc=t.transitions.some(e=>e[0]==='IN_PROGRESS'&&e[1]==='ESCALATED');
        require(typeof t.planned_detour==='boolean'&&t.detour_observed===hasHold&&t.detour_not_observed_with_escalation===(t.planned_detour&&!hasHold&&hasEsc),'Detour discrepancy');
        expected+=Number(t.planned_detour);observed+=Number(t.planned_detour&&hasHold);skipped+=Number(t.detour_not_observed_with_escalation);
        count+=t.event_count;data[t.step]={events:t.event_count,transitions:t.transitions,detourMissed:t.detour_not_observed_with_escalation};
      }
      by[c.key]={tasks:data,events:Object.values(data).reduce((n,t)=>n+t.events,0)};
    }
    require(count===w.publication_count,'World event count mismatch');events+=count;worlds[d.world_key]={checkpoints:by,events:count};
  }
  const t=report.totals;
  require(report.worlds.length===13&&checkpoints===70&&tasks===153&&t.worlds===13&&t.checkpoints===70&&t.tasks===153&&events===t.verified_native_events&&expected===13&&t.detours_expected===13&&observed===t.detours_observed&&skipped===t.detours_not_observed_with_escalation&&report.all_planned_detours_observed===(observed===13),'Report totals mismatch');
  return {capturedAt:report.captured_at,worlds,events,observed,skipped};
}

function bindingLinks(root,details,world){
  try{
    const b=read(root,BINDINGS);
    require(b.universe===C&&same(b.worlds.map(x=>x.key),details.worlds.map(x=>x.world_key)),'Binding World scope');
    for(const d of details.worlds){
      const w=b.worlds.find(x=>x.key===d.world_key);
      require(w.slug===d.world_key+'-050'&&w.workflow?.state==='verified'&&same(w.checkpoints.map(c=>c.checkpoint),d.checkpoints.map(c=>c.key)),'Binding checkpoint scope');
      for(const dc of d.checkpoints){
        const c=w.checkpoints.find(x=>x.checkpoint===dc.key);
        require(uuid.test(c.case_id)&&/^\d+$/.test(String(c.topic_id))&&same(c.tasks.map(t=>t.step),dc.tasks.map(t=>t.step))&&c.tasks.every(t=>uuid.test(t.id)),'Binding task scope');
      }
    }
    const w=b.worlds.find(x=>x.key===world);
    return Object.fromEntries(w.checkpoints.map(c=>[c.checkpoint,{caseId:c.case_id,topicId:String(c.topic_id)}]));
  }catch{return null;}
}
export function readLocalEvidence(root,details,world,dev,hostname){
  // Do not even open private files during a public build or on a non-loopback host.
  if(!localMode(dev,hostname))return {mode:'public'};
  try{
    const r=validateReport(read(root,REPORT),details);
    return {mode:'audit',capturedAt:r.capturedAt,world:r.worlds[world],links:bindingLinks(root,details,world)};
  }catch{return {mode:'unavailable'};}
}
const esc = v=>String(v??'').replace(/[&<>"']/g,x=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[x]));
const ext = (label,href,cls='')=>'<a class="'+esc(cls)+'" href="'+esc(href)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+' <span aria-hidden="true">↗</span></a>';
const statusLabels={PENDING:['En attente','Pending'],IN_PROGRESS:['En cours','In progress'],ESCALATED:['Escalade','Escalated'],ON_HOLD:['En pause','On hold'],COMPLETED:['Terminée','Completed']};
const relationLabels={qualified_local:['Qualifié localement','Locally qualified'],implemented_owner:['Implémenté chez le propriétaire','Implemented by owner'],documented:['Documenté','Documented'],candidate:['Candidat','Candidate'],optional:['Facultatif','Optional']};
const statusClass = s=>s==='qualified_local'?'qualified':s==='candidate'?'candidate':'documented';
const sourceLabel = e=>e?.repo?.split('/').at(-1)+' · '+e?.path;
function graph(p,locale,focus,aligned,registry,local){
  const L=(fr,en)=>locale==='fr'?fr:en, S=x=>esc(x?.[locale]);
  const defaultNode=p.id==='decision'?'orgo-work':p.spine[0].id;
  const association=(kind,ref)=>{
    if(!aligned)return '';
    const r=aligned.relations.find(x=>x.path===p.id&&x.kind===kind&&x.ref===ref);
    if(!r)return '<small class="kw-align-unmapped">'+L('Non associé à ce scénario','Not mapped to this scenario')+'</small>';
    const href=auditURL(registry,aligned.world_key,locale,{path:p.id,kind,ref},local);
    return '<div class="kw-align-relation"><span>'+esc(scopeLabel(r.scope,locale))+'</span>'+ext(L('Ouvrir dans Audit','Open in Audit'),href,'kw-align-link')+'</div>';
  };
  const flag=(s)=>'<span class="kw-chip '+statusClass(s)+'">'+esc(relationLabels[s]?.[locale==='fr'?0:1]||s)+'</span>';
  return '<section class="kw-graph-panel" data-kw-path-panel="'+esc(p.id)+'"'+(p.id==='decision'?'':' hidden')+'>'+
    '<p class="kw-graph-summary">'+S(p.summary)+'</p>'+
    '<div class="kw-spine" style="--kw-nodes:'+p.spine.length+'">'+p.spine.map((n,i)=>{
      const desc=n.description[locale];
      return '<div class="kw-node-wrap"><button class="kw-node" type="button" data-kw-node="'+esc(n.id)+'" aria-pressed="'+String(n.id===defaultNode)+'"><span class="kw-node-kind">'+esc(n.kind==='protocol'?L('Protocole','Protocol'):n.kind==='artifact'?L('Artefact','Artifact'):L('Système','System'))+'</span><strong>'+S(n.label)+'</strong><span>'+esc(desc)+'</span></button>'+
      (i<p.spine_links.length?'<span class="kw-edge" aria-hidden="true">→</span>':'')+'</div>';
    }).join('')+'</div>'+
    '<div class="kw-graph-inspect">'+p.spine.map(n=>{
      const edges=p.spine_links.filter(e=>e.from===n.id||e.to===n.id);
      const branches=p.branches.filter(b=>p.spine[b.anchor]?.id===n.id);
      return '<div data-kw-node-panel="'+esc(n.id)+'"'+(n.id===defaultNode?'':' hidden')+'><h3>'+S(n.label)+'</h3><p>'+S(n.description)+'</p>'+
      association('node',n.id)+'<div class="kw-relations">'+edges.map(e=>'<div class="kw-relation"><div class="kw-relation-head"><strong>'+S(e.label)+'</strong>'+flag(e.status)+'</div>'+(e.contract?'<code>'+esc(e.contract)+'</code>':'')+'<small>'+esc(sourceLabel(e.evidence))+'</small>'+association('link',e.from+'>'+e.to)+'</div>').join('')+'</div>'+
      (branches.length?'<details class="kw-branches"><summary>'+L('Branches contextuelles documentées','Documented contextual branches')+' ('+branches.length+')</summary>'+branches.map(b=>'<div class="kw-branch"><div class="kw-relation-head"><strong>'+S(b.label)+'</strong>'+flag(b.status)+'</div><p>'+S(b.description)+'</p><small>'+b.steps.map(s=>S(s.label)).join(' → ')+'</small>'+(b.contract?'<code>'+esc(b.contract)+'</code>':'')+'<small>'+esc(sourceLabel(b.evidence))+'</small>'+association('branch',b.id)+'</div>').join('')+'</details>':'')+'</div>';
    }).join('')+'</div></section>';
}
function taskHtml(t,ev,locale){
  const L=(fr,en)=>locale==='fr'?fr:en;
  if(!ev)return '<li class="kw-task"><span class="kw-task-icon" aria-hidden="true">○</span><span>'+esc(t.title[locale])+'</span><small class="kw-task-state">'+L('Revue prévue','Planned review')+'</small></li>';
  const count=ev.transitions.filter(e=>e[0]==='ESCALATED'&&e[1]==='IN_PROGRESS').length;
  const state=s=>esc(statusLabels[s]?.[locale==='fr'?0:1]||s);
  return '<li class="kw-task kw-task-done"><span class="kw-task-icon" aria-hidden="true">✓</span><div><strong>'+esc(t.title[locale])+'</strong><small>'+ev.events+' '+L('événements natifs corroborés','corroborated native events')+'</small>'+
    (ev.detourMissed?'<small class="kw-warn">'+L('Pause/reprise non réalisée : escalade native','Hold/resume not observed: native escalation')+'</small>':'')+
    '<details class="kw-history"><summary>'+L('Historique des transitions','Transition history')+(count?' · '+count+' '+L('réouvertures','reopens'):'')+'</summary><ol>'+ev.transitions.map(e=>'<li>'+state(e[0])+' <span aria-hidden="true">→</span> '+state(e[1])+'</li>').join('')+'</ol></details></div><small class="kw-task-state">'+L('Terminée · vérifiée','Completed · verified')+'</small></li>';
}

export function renderWorldDetail({world,worlds,detail,focus,image,evidence,locale,alignment}){
  const L=(fr,en)=>locale==='fr'?fr:en,S=x=>esc(x?.[locale]),isLocal=evidence.mode!=='public', audited=evidence.mode==='audit';
  const aligned=alignment?.worlds.find(w=>w.world_key===world.world_key);
  const initiativeURL=(isLocal?'http://127.0.0.1:21120':'https://initkoa.org')+(locale==='fr'?'/fr/connections':'/connections')+'?type=worlds&world='+encodeURIComponent(world.world_key);
  const alignmentUI=aligned?'<div class="kw-alignment"><div><h3>'+L('Alignement avec GitHub Audit','GitHub Audit alignment')+'</h3><p>'+S(aligned.intent)+'</p><p>'+L('Chaîne KSM commune : DecisionRecord → IK → Orgo → publication KSM spécifique. Les contrats génériques affichés sont des références, pas des attestations de conformité KSM.','Common KSM chain: DecisionRecord → IK → Orgo → specific KSM publication. Generic contracts shown are reference interfaces, not KSM compliance attestations.')+'</p></div><div class="kw-native-links">'+ext(L('Parcours principal du scénario','Primary scenario path'),auditURL(alignment,aligned.world_key,locale,{path:aligned.primary_path},isLocal),'kw-primary')+(isLocal?ext(L('Audit public','Public Audit'),auditURL(alignment,aligned.world_key,locale,{path:aligned.primary_path},false),'kw-outline'):'')+ext(L('Connexions initkOA','initkOA Connections'),initiativeURL,'kw-outline')+'</div><div class="kw-align-apps">'+aligned.apps.map(a=>'<div>'+ext(a.slug,auditURL(alignment,aligned.world_key,locale,{app:a.slug},isLocal),'kw-align-link')+'<small>'+esc(scopeLabel(a.scope,locale))+'</small></div>').join('')+'</div></div>':'';
  const n=detail.checkpoints.length,t=detail.checkpoints.reduce((s,c)=>s+c.tasks.length,0);
  const idx=worlds.findIndex(w=>w.world_key===world.world_key),prev=worlds[idx-1],next=worlds[idx+1];
  const worldHref=w=>'/'+locale+'/worlds/'+w.world_key+'/';
  const art=image.src?'<img class="kw-art" src="'+esc(image.src)+'" alt="'+esc(world[locale].title)+'" decoding="async" fetchpriority="high">':'<div class="kw-no-art"><span>'+L('Illustration non disponible','Illustration unavailable')+'</span></div>';
  let auditLabel='';
  if(audited){
    const stamp=new Intl.DateTimeFormat(locale==='fr'?'fr-CA':'en-CA',{dateStyle:'medium',timeStyle:'short',timeZone:'America/Toronto'}).format(new Date(evidence.capturedAt));
    auditLabel='<div class="kw-audit-banner"><div><span class="kw-chip qualified">'+L('Audit local 0.10.1 vérifié','Local audit 0.10.1 verified')+'</span><p>'+L('Relevé final daté, pas une lecture en temps réel','Dated final readback, not a live reading')+' · '+esc(stamp)+'</p></div>'+ext(L('Console native','Native console'),'http://127.0.0.1:4329/','kw-outline')+'</div>';
  }else if(isLocal)auditLabel='<div class="kw-audit-banner"><p>'+L('Rapport local absent ou non conforme : le parcours présenté reste éditorial.','Local report missing or invalid: the journey remains editorial.')+'</p>'+ext(L('Console native','Native console'),'http://127.0.0.1:4329/','kw-outline')+'</div>';
  const kx='http://127.0.0.1:21130/u/'+C+'/w/'+world.world_key+'/ethikos/deliberate/';
  const controls=detail.checkpoints.map((c,i)=>'<button type="button" class="kw-stage" data-kw-stage="'+esc(c.key)+'" aria-pressed="'+String(i===0)+'"><span class="kw-stage-dot" aria-hidden="true">'+(audited?'✓':esc(c.key))+'</span><strong>'+S(c.title)+'</strong><small>'+c.tasks.length+' '+L('tâches','tasks')+'</small></button>').join('');
  const stagePanels=detail.checkpoints.map((c,i)=>{
    const ev=audited?evidence.world.checkpoints[c.key]:null;const links=audited?evidence.links?.[c.key]:null;
    return '<section class="kw-stage-panel" data-kw-stage-panel="'+esc(c.key)+'"'+(i===0?'':' hidden')+'><div class="kw-stage-heading"><div><p class="kw-stage-id">'+esc(c.key)+' · '+L('Étape du scénario','Scenario stage')+'</p><h3>'+S(c.title)+'</h3></div><span class="kw-chip '+(audited?'qualified':'documented')+'">'+(audited?L('Dossier résolu','Case resolved'):L('Parcours prévu','Planned stage'))+'</span></div><p class="kw-description">'+S(c.description)+'</p>'+
    (links?'<div class="kw-native-links">'+ext(L('Délibération Konnaxion','Konnaxion discussion'),kx+links.topicId,'kw-outline')+ext(L('Dossier Orgo','Orgo case'),'http://127.0.0.1:21110/cases/'+links.caseId,'kw-outline')+ext(L('Preuves natives','Native evidence'),'http://127.0.0.1:21131/api/u/'+C+'/w/'+world.world_key+'/ethikos/topics/'+links.topicId+'/orgo-impacts/','kw-outline')+'</div>':'')+
    '<h4>'+L('Tâches Orgo du scénario','Scenario Orgo tasks')+'</h4><ul class="kw-tasks">'+c.tasks.map(x=>taskHtml(x,ev?.tasks[x.step],locale)).join('')+'</ul></section>';
  }).join('');
  const nav=(w,kind)=>w?'<a class="kw-neighbor" href="'+esc(worldHref(w))+'"><small>'+esc(kind)+'</small><strong>'+esc(w[locale].title)+'</strong></a>':'<span></span>';
  return '<article class="kw-detail" data-kw-detail><nav class="kw-breadcrumb"><a href="/'+locale+'/worlds/#'+esc(world.world_key)+'">← '+L('Mosaïque des 13 Worlds','13 Worlds mosaic')+'</a><span>'+esc(world.world_key)+'</span></nav>'+
    '<section class="kw-hero"><figure class="kw-hero-image">'+art+'</figure><div class="kw-hero-copy"><div class="kw-hero-eyebrow"><span class="kw-chip documented">'+L('Scénario de simulation','Simulation scenario')+'</span></div><h1>'+esc(world[locale].title)+'</h1><p class="kw-story">'+esc(world[locale].story)+'</p><div class="kw-benefit"><h2>'+L('Ce qui change','What changes')+'</h2><p>'+S(detail.benefit)+'</p></div><div class="kw-hero-actions"><a class="kw-primary" href="#kw-journey">'+L('Explorer le parcours','Explore the journey')+' ↓</a><a class="kw-outline" href="#kw-workflow">'+L('Voir le workflow','View the workflow')+'</a></div></div></section>'+
    auditLabel+'<section class="kw-metrics" aria-label="'+L('Indicateurs du scénario','Scenario metrics')+'"><div><strong>'+(audited?n+'/'+n:n)+'</strong><small>'+ (audited?L('Dossiers résolus','Resolved cases'):L('Étapes scénarisées','Scenario stages'))+'</small></div><div><strong>'+(audited?t+'/'+t:t)+'</strong><small>'+(audited?L('Tâches terminées','Completed tasks'):L('Tâches prévues','Planned tasks'))+'</small></div><div><strong>'+(audited?evidence.world.events:world.systems.length)+'</strong><small>'+(audited?L('Retours vérifiés','Verified returns'):L('Systèmes mobilisés','Systems involved'))+'</small></div></section>'+
    '<section class="kw-section" id="kw-journey"><div class="kw-section-heading"><div><h2>'+L('Le parcours, étape par étape','The journey, step by step')+'</h2><p>'+L('Sélectionne une étape pour découvrir les décisions et les tâches.','Select a stage to explore the decisions and tasks.')+'</p></div></div><div class="kw-stage-list" style="--kw-nodes:'+n+'" aria-label="'+L('Étapes','Stages')+'">'+controls+'</div><div class="kw-journey-body">'+stagePanels+'</div></section>'+
    '<section class="kw-section" id="kw-workflow"><div class="kw-section-heading"><div><h2>'+L('Comment les systèmes collaborent','How the systems collaborate')+'</h2><p>'+L('Parcours focalisés inspirés de la cartographie GitHub Audit. Les relations documentées ne sont pas toutes des opérations de ce World.','Focused paths from the GitHub Audit map. Documented relations are not all operations of this World.')+'</p></div>'+ext('GitHub Audit',focus.publication_url,'kw-outline')+'</div>'+
    '<div class="kw-context"><div><h3>'+L('Participants','Participants')+'</h3><p>'+S(detail.participants)+'</p></div><div><h3>'+L('Connaissance mobilisée','Knowledge involved')+'</h3><p>'+S(detail.knowledge)+'</p></div></div>'+
    '<div class="kw-systems" aria-label="'+L('Systèmes de ce scénario','Systems in this scenario')+'">'+world.systems.map(s=>'<span>'+esc(s)+'</span>').join('')+'</div>'+
    alignmentUI+'<div class="kw-path-switch" aria-label="'+L('Parcours d’architecture','Architecture paths')+'">'+focus.paths.map((p,i)=>'<button type="button" data-kw-path="'+esc(p.id)+'" aria-pressed="'+String(i===0)+'">'+S(p.title)+'</button>').join('')+'</div>'+
    focus.paths.map(p=>graph(p,locale,focus,aligned,alignment,isLocal)).join('')+
    '<p class="kw-provenance">'+L('Référence d’architecture','Architecture reference')+' : '+esc(focus.owner_repository)+' · '+esc(focus.owner_commit.slice(0,12))+' · '+esc(focus.source_file)+'. '+L('Statuts de relation de la publication de référence, pas une certification générale.','Relation statuses from the reference publication, not general certification.')+'</p></section>'+
    '<aside class="kw-disclaimer"><strong>'+L('Périmètre de la démonstration','Demonstration scope')+'</strong><p>'+L('Ces situations et résultats sont synthétiques. Ils ne prouvent aucune intervention physique, autorisation, relation institutionnelle ou validation clinique ou juridique réelle.','These situations and results are synthetic. They do not prove any physical intervention, authorization, institutional relationship or real clinical or legal validation.')+'</p></aside>'+
    '<nav class="kw-neighbors" aria-label="'+L('Autres scénarios','Other scenarios')+'">'+nav(prev,L('← Précédent','← Previous'))+nav(next,L('Suivant →','Next →'))+'</nav></article>';
}
