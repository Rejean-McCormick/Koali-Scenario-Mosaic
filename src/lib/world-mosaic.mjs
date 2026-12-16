// The current catalogue uses the original dashboard's DOM contract, CSS and
// interaction engine. The editorial metadata is a separate navigation lens.
import { existsSync } from 'node:fs';
import { join } from 'node:path';
import worlds from '../data/mosaic-worlds.v1.json' with { type: 'json' };
import presentation from '../data/world-mosaic-presentation.v1.json' with { type: 'json' };
import systemCatalog from '../data/system-catalog.json' with { type: 'json' };

const esc = value => String(value ?? '').replace(/[&<>"']/g, ch => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[ch]));
const json = value => JSON.stringify(value).replace(/</g, '\\u003c');
const localeText = {
  fr:{ simulation:'Simulation', inside:'Dans Koali', path:'Systèmes mobilisés', scope:'Échelle', stakes:'Enjeux', category:'Domaine', allCategories:'Tous les domaines', allScales:'Toutes les échelles', allStakes:'Tous les enjeux', systems:'Système', allSystems:'Tous les systèmes', search:'Rechercher un scénario, un enjeu ou un système…', surprise:'Au hasard', reset:'Réinitialiser', scenarios:'scénarios', singular:'scénario', open:'Ouvrir le scénario complet', response:'Le scénario', hint:'Survolez ou sélectionnez un hexagone pour découvrir le scénario. Cliquez pour ouvrir sa fiche.', title:'Mosaïque de scénarios Koali', description:'13 mondes de simulation, organisés par domaine.', note:'Scénarios de simulation — intégrations opérationnelles non attestées.', fallback:'Illustration générique', noResults:'Aucun scénario ne correspond aux filtres.' },
  en:{ simulation:'Simulation', inside:'Inside Koali', path:'Systems involved', scope:'Scale', stakes:'Stakes', category:'Domain', allCategories:'All domains', allScales:'All scales', allStakes:'All stakes', systems:'System', allSystems:'All systems', search:'Search a scenario, stake or system…', surprise:'Surprise me', reset:'Reset', scenarios:'scenarios', singular:'scenario', open:'Open the full scenario', response:'The scenario', hint:'Hover or select a hexagon to explore a scenario. Click to open its full story.', title:'Koali Scenario Mosaic', description:'13 simulated worlds, grouped by domain.', note:'Simulation scenarios — operational integrations not attested.', fallback:'Generic illustration', noResults:'No scenario matches the selected filters.' }
};
const frScales={individual:'Individu',team:'Équipe',organization:'Organisation',community:'Communauté',institution:'Institution',network:'Réseau'};
const frStakes={safety:'Sécurité',continuity:'Continuité',service_quality:'Qualité des services',access:'Accès',education:'Éducation',equity:'Équité',privacy:'Vie privée',research:'Recherche',knowledge:'Savoir',rights:'Droits',public_safety:'Sécurité publique',trust:'Confiance',dignity:'Dignité',health:'Santé',identity:'Identité',public_value:'Intérêt public',money:'Coûts financiers',culture:'Culture',innovation:'Innovation'};
const levels={individual:1,team:1,organization:2,institution:2,community:3,network:3};
const localize=(locale,dict,k)=>locale==='fr'?(dict[k]??k):k.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase());
const fold=s=>s.normalize('NFD').replace(/\p{Diacritic}/gu,'').toLocaleLowerCase();
const systemKey=s=>s.toLowerCase().replace(/\s+/g,'-').replace('smartvote','smart-vote');
const lookup=new Map(presentation.territories.map(t=>[t.key,t]));
const metadata=presentation.worlds;
const unique=a=>[...new Set(a)];
const rings=level=>'<div class="preview-metric-visual preview-metric-visual--scale" data-preview-scale-visual data-level="'+level+'" aria-hidden="true">'+[1,2,3,4].map(i=>'<span class="metric-scale-ring metric-scale-ring--'+i+'" data-step="'+i+'"></span>').join('')+'</div>';
const renderSystems=rows=>rows.map(s=>'<span class="system-route" data-system-key="'+esc(s.key)+'" title="'+esc(s.description)+'"><strong>'+esc(s.label)+'</strong>'+(s.description?'<small>'+esc(s.description)+'</small>':'')+'</span>').join('');
function imageFor(world, territory, assetPrefix) {
  const folder='worlds/images/';
  const filename=world.world_key+'.png';
  const small=world.world_key+'-418.png';
  if(existsSync(join(process.cwd(),'public',folder,filename))){
    return {src:assetPrefix+folder+filename,
      srcset:existsSync(join(process.cwd(),'public',folder,small))?assetPrefix+folder+small+' 418w, '+assetPrefix+folder+filename+' 627w':'',
      sizes:'(min-width: 1120px) 292px, 50vw',isFallback:false};
  }
  return {src:assetPrefix+'scenarios/fallback/'+territory.fallback+'.svg',srcset:'',sizes:'',isFallback:true};
}
export function getWorldMosaicData(locale,{assetPrefix='/',detailPrefix='/'+locale+'/worlds/'}={}) {
  const s=localeText[locale];
  if(!s)throw Error('Unsupported locale');
  if(worlds.length!==13||Object.keys(metadata).length!==13)throw Error('Expected 13 Worlds');
  return worlds.map(w=>{
    const m=metadata[w.world_key], territory=lookup.get(m?.territory);
    if(!territory||!levels[m.scale]||!m.focus[locale]||!m.short[locale])throw Error('Missing presentation metadata: '+w.world_key);
    const systems=w.systems.map(label=>{
      const key=systemKey(label);
      return {key,label,description:systemCatalog[key]?.description?.[locale]??''};
    });
    const image=imageFor(w,territory,assetPrefix);
    const stakes=m.stakes.map(k=>localize(locale,frStakes,k));
    const scale=localize(locale,frScales,m.scale);
    return {
      id:w.world_key,order:w.order,displayId:s.simulation,title:w[locale].title,short:m.short[locale],
      family:territory[locale],familyId:territory.key,hook:m.focus[locale],summary:w[locale].story,
      scaleKey:m.scale,scale,scaleLevel:levels[m.scale],scalePath:scale,
      stakes,stakesKeys:m.stakes,systems,systemKeys:systems.map(x=>x.key),mechanisms:[],
      image:{...image,alt:image.isFallback?s.fallback+' — '+w[locale].title:w[locale].title},
      href:detailPrefix+w.world_key+(detailPrefix.startsWith('./')?'/'+'index.html':'/'),
      search:fold([w[locale].title,w[locale].story,m.focus[locale],territory[locale],...stakes,...w.systems,scale].join(' '))
    };
  });
}
function options(items,all){return '<option value="">'+esc(all)+'</option>'+items.map(([v,label])=>'<option value="'+esc(v)+'">'+esc(label)+'</option>').join('')}
function select(key,label,all,items){return '<label class="filter-box"><span>'+esc(label)+'</span><select data-mosaic-filter="'+key+'">'+options(items,all)+'</select></label>'}
export function renderWorldMosaic(locale, opts={}) {
  const s=localeText[locale], rows=getWorldMosaicData(locale,opts);
  const first=rows[0], byId=Object.fromEntries(rows.map(x=>[x.id,x]));
  const territories=presentation.territories;
  const scales=unique(rows.map(x=>x.scaleKey)).map(k=>[k,localize(locale,frScales,k)]);
  const stakes=unique(rows.flatMap(x=>x.stakesKeys)).map(k=>[k,localize(locale,frStakes,k)]).sort((a,b)=>a[1].localeCompare(b[1],locale));
  const systems=[...new Map(rows.flatMap(x=>x.systems.map(s=>[s.key,s.label]))).entries()].sort((a,b)=>a[1].localeCompare(b[1],locale));
  const cells=[], labels=[];
  territories.forEach((t,i)=>{
    const x=(i%3)*333.333+166.666, y=i<3?90:260;
    const group=rows.filter(r=>r.familyId===t.key);
    labels.push('<div class="territory-label family-'+t.key+'" data-territory-id="'+t.key+'" style="--territory-x:'+(x/10)+'%;--territory-y:'+((y-60)/340*100)+'%;--territory-w:30%"><span class="territory-label__line" data-territory-line>'+esc(t[locale])+'</span></div>');
    group.forEach((r,j)=>{
      const cx=x+(j-(group.length-1)/2)*92, size=34;
      const points=Array.from({length:6},(_,k)=>{const a=Math.PI/3*k-Math.PI/6;return (cx+size*Math.cos(a)).toFixed(2)+','+(y+size*Math.sin(a)).toFixed(2)}).join(' ');
      cells.push('<a class="mosaic-cell family-'+t.key+(r.id===first.id?' is-active':'')+'" href="'+esc(r.href)+'" data-scenario-id="'+esc(r.id)+'" data-family="'+t.key+'" aria-label="'+esc(r.title)+'" tabindex="0"'+(r.id===first.id?' aria-current="true"':'')+'><polygon points="'+points+'"/><text class="world-cell-label" x="'+cx+'" y="'+(y+52)+'" text-anchor="middle">'+esc(r.short)+'</text><title>'+esc(r.title)+'</title></a>');
    });
  });
  const image=first.image;
  const preview='<section class="scenario-preview" data-preview-swipe="true" data-preview-selected="true">'+
    '<div class="preview-image-shell"><img data-preview-image data-image-state="scenario" src="'+esc(image.src)+'" '+(image.srcset?'srcset="'+esc(image.srcset)+'" sizes="'+esc(image.sizes)+'"':'')+' alt="'+esc(image.alt)+'"></div>'+
    '<div class="preview-copy"><p class="preview-eyebrow"><span data-preview-id>'+esc(first.displayId)+'</span> · <span data-preview-category>'+esc(first.family)+'</span></p>'+
    '<h1 data-preview-title>'+esc(first.title)+'</h1><p class="preview-summary" data-preview-summary>'+esc(first.hook)+'</p>'+
    '<div class="preview-metrics-row" data-preview-metrics-row><div class="preview-metric"><span>'+esc(s.scope)+'</span>'+rings(first.scaleLevel)+'<strong data-preview-scale>'+esc(first.scale)+'</strong></div>'+
    '<div class="preview-metric"><span>'+esc(s.stakes)+'</span><strong data-preview-stakes>'+esc(first.stakes.join(' · '))+'</strong></div></div>'+
    '<div class="preview-koali" data-preview-koali-wrap><span>'+esc(s.response)+'</span><p data-preview-koali>'+esc(first.summary)+'</p></div>'+
    '<a class="preview-cta world-full-link" data-preview-link href="'+esc(first.href)+'">'+esc(s.open)+' →</a></div>'+
    '<aside class="preview-profile" data-preview-profile data-family="'+first.familyId+'"><div class="profile-heading"><span class="profile-title">'+esc(s.inside)+'</span><span class="profile-section-label">'+esc(s.path)+'</span></div>'+
    '<div class="profile-systems"><div class="system-route-list" data-preview-system-list tabindex="0" aria-label="'+esc(s.path)+'">'+renderSystems(first.systems)+'</div></div></aside></section>';
  const controls='<div class="mosaic-controls"><label class="search-box"><span class="sr-only">'+esc(s.search)+'</span><input data-mosaic-search type="search" placeholder="'+esc(s.search)+'"></label>'+
    select('family',s.category,s.allCategories,territories.map(t=>[t.key,t[locale]]))+
    select('scale',s.scope,s.allScales,scales)+select('stakes',s.stakes,s.allStakes,stakes)+select('system',s.systems,s.allSystems,systems)+
    '<button class="ghost-button" data-mosaic-surprise>'+esc(s.surprise)+'</button><button class="ghost-button" data-mosaic-reset>'+esc(s.reset)+'</button><output aria-live="polite" data-mosaic-result-count>'+rows.length+' '+esc(s.scenarios)+'</output></div>';
  const legend='<div class="territory-legend sr-only">'+territories.map(t=>'<span>'+esc(t[locale])+'</span>').join('')+'</div>';
  return '<div class="mosaic-experience world-mosaic" data-mosaic-root data-initial-id="'+first.id+'">'+preview+controls+legend+
    '<div class="mosaic-stage"><div class="mosaic-scroll"><div class="mosaic-canvas" data-mosaic-canvas data-active-territory="'+first.familyId+'"><svg class="mosaic" viewBox="0 0 1000 340" role="group" aria-labelledby="mosaic-title mosaic-description" preserveAspectRatio="xMidYMid meet"><title id="mosaic-title">'+esc(s.title)+'</title><desc id="mosaic-description">'+esc(s.description)+'</desc>'+cells.join('')+'</svg><div class="territory-label-layer" aria-hidden="true" data-territory-label-layer>'+labels.join('')+'</div></div></div><p class="mosaic-hint">'+esc(s.hint)+'</p></div><p class="world-no-results" data-world-no-results hidden role="status">'+esc(s.noResults)+'</p><p class="world-status">'+esc(s.note)+'</p><script type="application/json" data-mosaic-data>'+json(byId)+'</script><script type="application/json" data-mosaic-i18n>'+json({scenarios:s.scenarios,scenarioSingular:s.singular})+'</script></div>';
}
