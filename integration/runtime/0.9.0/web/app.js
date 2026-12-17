'use strict';
const $=id=>document.getElementById(id);
let data={worlds:[],totals:{},phase:'loading'}, lang='fr', selected=null, checkpoint=null, replay=false, replayIndex=0, lastCapture=null;
const L=(fr,en)=>lang==='fr'?fr:en;
const statusMap={PENDING:['En attente','Pending'],IN_PROGRESS:['En cours','In progress'],ON_HOLD:['En pause','On hold'],ESCALATED:['Escalade','Escalated'],COMPLETED:['Terminée','Completed'],FAILED:['Échec','Failed'],CANCELLED:['Annulée','Cancelled']};
const classify=s=>s==='COMPLETED'?'verified':['ESCALATED','FAILED','CANCELLED','ON_HOLD'].includes(s)?'attention':s==='IN_PROGRESS'?'active':'waiting';
function status(s){const entry=statusMap[s];return entry?L(...entry):s;}
function phase(s){return {verified:L('Tâches et preuves vérifiées','Tasks and evidence verified'),attention:L('À examiner','Needs review'),active:L('En cours / retour à confirmer','Active / evidence pending'),waiting:L('Non déclenché','Not started')}[s]||s}
function el(tag,text,cls){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e}
function a(text,href){const e=el('a',text);e.href=href;e.target='_blank';e.rel='noopener noreferrer';return e}
function btn(text,fn,cls){const e=el('button',text,cls);e.type='button';e.addEventListener('click',fn);return e}
function setText(id,s){$(id).textContent=s}
function formatTime(s){if(!s)return '—';const t=new Date(s);return Number.isNaN(t.valueOf())?s:t.toLocaleString(lang==='fr'?'fr-CA':'en-CA')}
function labels(){
 document.documentElement.lang=lang;setText('language',lang==='fr'?'EN':'FR');
 setText('heading',L('13 Worlds en activité','13 live Worlds'));setText('intro',L('Suivi des tâches Orgo et des preuves Konnaxion. Simulation privée, sans résultat institutionnel réel.','Orgo tasks and Konnaxion evidence. Private simulation, not real institutional outcomes.'));
 setText('mosaic',L('Mosaïque','Mosaic'));$('mosaic').href='http://localhost:4321/'+lang+'/worlds/';document.querySelector('.brand').href=$('mosaic').href;
 setText('findlabel',L('Trouver un World','Find a World'));$('search').placeholder=L('Chantier, hôpital, école…','Roadworks, hospital, school…');
 setText('filterlabel',L('États','Status'));Array.from($('filter').options).forEach((o,i)=>o.textContent=[L('Tous les Worlds','All Worlds'),L('À examiner','Needs review'),L('En cours','Active'),L('Toutes étapes vérifiées','All stages verified')][i]);
 setText('footer',L('Lecture automatique : 3 minutes entre les relevés. Les commandes de revue sont explicites, dans PowerShell.','Automatic readback: 3 minutes between sweeps. Review commands are explicit, in PowerShell.'));
}
function banner(){
 const current=data.phase==='ready';
 $('indicator').className='dot '+data.phase;
 setText('phase',current?L('Relevé natif disponible','Native snapshot available'):data.phase==='error'?L('Lecture interrompue — données non actualisées','Readback interrupted — stale data'):L('Lecture en cours','Reading live systems'));
 setText('captured',(data.captured_at?L('Dernier relevé : ','Last snapshot: ')+formatTime(data.captured_at)+' · ':'')+(data.progress||''));
}
function summary(){
 const t=data.totals||{},status=t.task_status||{},ops=t.operations||{};
 const fields=[[t.worlds,'13',L('Worlds observés','Worlds observed')],[t.verified_checkpoints,'70',L('Étapes avec preuves de fin','Stages with completion evidence')],[status.COMPLETED??(t.tasks?0:null),'153',L('Tâches terminées','Completed tasks')],[(t.tasks?['ESCALATED','ON_HOLD','FAILED','CANCELLED'].reduce((n,s)=>n+(status[s]||0),0):null),null,L('Tâches à examiner','Tasks needing review')],[t.verified_events,t.publications,L('Retours corroborés','Corroborated returns')]];
 $('totals').replaceChildren(...fields.map(([v,total,caption])=>{const card=el('div',undefined,'stat');card.append(el('strong',v==null?'—':String(v)+(total!=null?'/'+total:'')),el('span',caption));return card}));
}
function worldState(w){return w.checkpoints.every(c=>c.state==='verified'&&c.case_status==='resolved')?'verified':w.checkpoints.some(c=>c.state==='attention')?'attention':'active'}
function title(w){return lang==='fr'?w.title:w.english}
function renderWorlds(){
 const q=$('search').value.toLowerCase().trim(); const f=$('filter').value;
 const filtered=data.worlds.filter(w=>(f==='all'||worldState(w)===f)&&[w.title,w.english,w.key,...w.systems].join(' ').toLowerCase().includes(q));
 $('worlds').replaceChildren(...filtered.map(w=>{
  const state=worldState(w),button=btn(undefined,()=>{selected=w.key;checkpoint=null;replay=false;renderWorlds();renderDetail();if(innerWidth<=1100)$('detail').scrollIntoView({behavior:'smooth',block:'start'})},'world');
  button.setAttribute('aria-pressed',String(selected===w.key));
  button.append(el('small',w.systems.slice(0,4).join(' · ')),el('strong',title(w)),el('span',phase(state),state));
  const strip=el('div',undefined,'strip');w.checkpoints.forEach(c=>{const s=el('span',undefined,c.state);s.title=c.key+' · '+phase(c.state);strip.append(s)});button.append(strip,el('small',w.checkpoints.filter(c=>c.state==='verified').length+'/'+w.checkpoints.length+' '+L('étapes corroborées','stages corroborated')));return button
 }));
 if(!filtered.length)$('worlds').append(el('p',data.worlds.length?L('Aucun World ne correspond.','No matching World.'):L('Le premier relevé prend environ deux minutes.','The first readback takes about two minutes.'),'empty'));
}
function cmd(parent,script,world,cp){
 const path='C:\\mycode\\kOA-Linux\\Koali_Scenario_Mosaic\\integration\\runtime\\0.9.0\\'+script;
 const value='& "'+path+'" -World '+world+(cp?' -Checkpoint '+cp:'');
 const box=el('div',value,'cmd');parent.append(box);
 const copy=btn(L('Copier la commande','Copy command'),async()=>{try{await navigator.clipboard.writeText(value);copy.textContent=L('Copié','Copied');copy.classList.add('verified')}catch{copy.textContent=L('Sélectionner et copier le texte','Select and copy text')}});parent.append(copy);
}
function renderDetail(){
 const container=$('detail');container.replaceChildren();
 const w=data.worlds.find(x=>x.key===selected)||data.worlds[0];
 if(!w){container.append(el('h2',L('En attente du relevé','Awaiting readback')),el('p',L('Aucune donnée fictive n’est substituée aux états natifs.','No fabricated substitute is shown for native state.'),'empty'));return}
 selected=w.key;
 const c=w.checkpoints.find(x=>x.key===checkpoint)||w.checkpoints.find(x=>x.state!=='verified'||x.case_status!=='resolved')||w.checkpoints.at(-1);checkpoint=c.key;
 container.append(el('small',w.key+' · '+L('version','release')+' '+w.release),el('h2',title(w)),el('p',lang==='fr'?w.story:w.story_en,'story'));
 const actions=el('div',undefined,'actions');
 actions.append(a('Mosaic','http://localhost:4321/'+lang+'/worlds/'+w.key+'/'),a('Konnaxion','http://127.0.0.1:21130/u/koali-scenario-mosaic/w/'+w.key+'/ethikos/deliberate/elite'),a('Orgo','http://127.0.0.1:21110/cases/'+c.case_id));
 container.append(actions,el('small',L('Dans Orgo, utiliser l’organisation ','In Orgo, use organization ')+w.slug+L('. Les sessions restent gérées par les applications.','. Sessions remain owned by the applications.')));
 const tabs=el('div',undefined,'tabs');w.checkpoints.forEach(x=>{const b=btn(x.key,()=>{checkpoint=x.key;replay=false;renderDetail()},'tab '+x.state);b.title=x.title;b.setAttribute('aria-pressed',String(x.key===c.key));tabs.append(b)});container.append(tabs);
 const pane=el('section',undefined,'checkpoint');pane.append(el('h3',c.title),el('p',c.description,'desc'),el('span',phase(c.state),'badge '+c.state),el('small',L('État du dossier : ','Case status: ')+c.case_status));
 const links=el('div',undefined,'actions');links.append(a(L('Sujet Konnaxion','Konnaxion topic'),'http://127.0.0.1:21130/u/koali-scenario-mosaic/w/'+w.key+'/ethikos/deliberate/'+c.topic_id),a(L('Preuves natives','Native evidence'),'http://127.0.0.1:21131/api/u/koali-scenario-mosaic/w/'+w.key+'/ethikos/topics/'+c.topic_id+'/orgo-impacts/'));pane.append(links);
 for(const t of c.tasks){const row=el('div',undefined,'task'),left=el('div');left.append(el('strong',t.title.replace(/^\[[^\]]+\]\s*/,'')),el('div',t.step+' · '+(t.proof?L('Dernier statut corroboré','Latest status corroborated'):L('Retour non corroboré ou non déclenché','Return not corroborated or not started')),'meta'));row.append(left,el('span',status(t.status),'badge '+classify(t.status)));pane.append(row)}
 const earlier=w.checkpoints.slice(0,w.checkpoints.indexOf(c)).every(x=>x.state==='verified'&&x.case_status==='resolved');
 if(data.phase!=='ready'){pane.append(el('p',L('Relevé non actualisé : aucune commande proposée.','Stale snapshot: no command suggested.'),'empty'))}
 else if(earlier && c.state==='waiting'){cmd(pane,'Advance-World.ps1',w.key)}
 else if(earlier && c.state==='verified'&&c.case_status!=='resolved'){cmd(pane,'Resolve-Checkpoint.ps1',w.key,c.key)}
 else if(earlier && ['active','attention'].includes(c.state)){cmd(pane,'Review-Checkpoint.ps1',w.key,c.key)}
 else if(!earlier){pane.append(el('p',L('Terminer et résoudre les étapes précédentes avant de progresser.','Complete and resolve previous stages before progressing.'),'empty'))}
 container.append(pane);
 const tl=el('section');const events=w.timeline.filter(e=>e.checkpoint===c.key);
 const toolbar=el('div',undefined,'toolbar');toolbar.append(el('h3',L('Chronologie native','Native timeline')),btn(replay?L('Tout afficher','Show all'):L('Rejouer','Replay'),()=>{replay=!replay;replayIndex=0;renderDetail()}));tl.append(toolbar);
 if(replay&&events.length){const controls=el('div',undefined,'toolbar'),slider=el('input');slider.type='range';slider.min='0';slider.max=String(events.length-1);slider.value=String(Math.min(replayIndex,events.length-1));slider.setAttribute('aria-label',L('Position du rejeu','Replay position'));slider.addEventListener('input',()=>{replayIndex=Number(slider.value);paintEvents()});controls.append(btn('−',()=>{replayIndex=Math.max(0,replayIndex-1);slider.value=String(replayIndex);paintEvents()}),slider,btn('+',()=>{replayIndex=Math.min(events.length-1,replayIndex+1);slider.value=String(replayIndex);paintEvents()}));tl.append(controls)}
 const list=el('ul',undefined,'timeline');tl.append(list);
 function paintEvents(){list.replaceChildren(...(replay?events.slice(0,replayIndex+1):events).map(e=>{const item=el('li');item.append(el('strong',e.step_ref+' · '+status(e.from)+' → '+status(e.to)),el('small',formatTime(e.occurred_at)+' · '+(e.verified?L('reçu corroboré','receipt corroborated'):L('reçu en attente','receipt pending'))));return item}));if(!events.length)list.append(el('li',L('Aucun changement publié.','No published changes.')))}
 paintEvents();container.append(tl);
}
function render(){labels();banner();summary();if(!selected&&data.worlds.length)selected=data.worlds[0].key;renderWorlds();renderDetail()}
$('language').addEventListener('click',()=>{lang=lang==='fr'?'en':'fr';render()});$('search').addEventListener('input',renderWorlds);$('filter').addEventListener('change',renderWorlds);
async function poll(){try{const response=await fetch('/state',{cache:'no-store'});if(!response.ok)throw new Error('HTTP');const next=await response.json();const changed=lastCapture!==next.captured_at||data.phase!==next.phase;data=next;lastCapture=next.captured_at;if(changed)render();else banner()}catch{data={...data,phase:'error',progress:L('Console inaccessible','Console unreachable')};render()}finally{setTimeout(poll,3000)}}
render();poll();
