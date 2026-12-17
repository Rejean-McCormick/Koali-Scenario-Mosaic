const fail=(t,m)=>{if(!t)throw new Error('KSM alignment: '+m);};
const root='https://rejean-mccormick.github.io/kOA-Digital-Ecosystem-GitHub-Audit/';
const mosaic='https://koaliscenariomosaic.netlify.app/';
const labels={
 native_chain:['Chaîne native KSM','KSM native chain'],
 ksm_forward:['Commande KSM (référence de contrat)','KSM command (contract reference)'],
 ksm_return:['Retour KSM spécifique (pas le contrat générique)','KSM-specific return (not the generic contract)'],
 composition:['Composition des World Packs','World Pack composition'],
 projection:['Projection Kristal des sources','Kristal source projection'],
 knowledge_context:['Contexte de connaissance','Knowledge context'],
 scenario_context:['Usage envisagé dans le scénario','Intended scenario use'],
 presentation:['Présentation du scénario','Scenario presentation']
};
export const scopeLabel=(scope,locale)=>labels[scope]?.[locale==='fr'?0:1]??scope;
export function auditURL(registry,world,locale,selection={},local=false){
 fail(registry.links.audit===root,'unexpected Audit destination');
 fail(/^ksm-[a-z0-9-]+$/.test(world)&&['fr','en'].includes(locale),'link scope');
 const u=new URL(local?'http://127.0.0.1:4330/':root);
 u.searchParams.set('lang',locale);u.searchParams.set('ksm-world',world);
 if(selection.app){u.searchParams.set('app',selection.app);u.hash='apps';}
 else{u.searchParams.set('parcours',selection.path||'decision');if(selection.kind&&selection.ref){u.searchParams.set('ksm-kind',selection.kind);u.searchParams.set('ksm-ref',selection.ref);}u.hash='cartographie';}
 return u.href;
}
export function validateAlignment(registry,worlds,details,focus){
 fail(registry.format==='koa.ksm.scenario-alignment.v1'&&registry.universe==='koali-scenario-mosaic'&&registry.links.audit===root&&registry.links.mosaic===mosaic&&registry.owner==='Rejean-McCormick/Koali-Scenario-Mosaic','registry scope');
 for(const k of ['owner_repository','owner_commit','source_sha256'])fail(registry.architecture[k]===focus[k],'architecture pin '+k);
 const ids=new Set(), allRelations=new Map();
 for(const p of focus.paths){
  for(const n of p.spine)allRelations.set(p.id+'|node|'+n.id,n);
  for(const e of p.spine_links)allRelations.set(p.id+'|link|'+e.from+'>'+e.to,e);
  for(const b of p.branches)allRelations.set(p.id+'|branch|'+b.id,b);
 }
 fail(registry.worlds.length===13&&worlds.length===13&&details.worlds.length===13,'world perimeter');
 let stages=0,tasks=0;
 for(const r of registry.worlds){
  const w=worlds.find(x=>x.world_key===r.world_key),d=details.worlds.find(x=>x.world_key===r.world_key);
  fail(w&&d&&!ids.has(r.world_key)&&w.order===r.order&&w.fr.title===r.title.fr&&w.en.title===r.title.en&&r.intent.fr&&r.intent.en,'identity/title');ids.add(r.world_key);
  fail(r.stages===d.checkpoints.length&&r.tasks===d.checkpoints.reduce((n,c)=>n+c.tasks.length,0),'editorial counts');
  stages+=r.stages;tasks+=r.tasks;
  fail(r.relations.some(x=>x.path===r.primary_path),'primary path not mapped');
  const seen=new Set();
  for(const x of r.relations){
   const key=x.path+'|'+x.kind+'|'+x.ref;fail(!seen.has(key)&&allRelations.has(key)&&labels[x.scope],'relation '+key);seen.add(key);
   if(['ksm_forward','ksm_return','native_chain','composition'].includes(x.scope))fail(x.path==='decision','native scope outside decision path');
  }
  for(const p of focus.paths.filter(p=>p.id==='decision')){
   for(const n of p.spine)fail(r.relations.some(x=>x.path===p.id&&x.kind==='node'&&x.ref===n.id&&x.scope==='native_chain'),'native node missing');
   for(const [i,e] of p.spine_links.entries())fail(r.relations.some(x=>x.path===p.id&&x.kind==='link'&&x.ref===e.from+'>'+e.to&&x.scope===(i<2?'ksm_forward':'ksm_return')),'native reference missing');
  }
  const apps=new Set();
  for(const a of r.apps){fail(a.repo==='Rejean-McCormick/'+a.slug&&/^[A-Za-z0-9_.-]+$/.test(a.slug)&&labels[a.scope]&&!apps.has(a.repo),'app association');apps.add(a.repo);}
  for(const n of ['Konnaxion','Orgo','Interaction-Kernel','Konnaxion-Worlds','Orgo-Worlds','Kristal-Framework','Koali-Scenario-Mosaic'])fail(apps.has('Rejean-McCormick/'+n),'common owner missing');
 }
 fail(stages===70&&tasks===153,'total perimeter');return true;
}
