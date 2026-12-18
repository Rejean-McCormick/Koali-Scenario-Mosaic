import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import vm from 'node:vm';
import {stripTypeScriptTypes} from 'node:module';
import {getWorldMosaicData} from '../src/lib/world-mosaic.mjs';
const rows=getWorldMosaicData('fr'), data=Object.fromEntries(rows.map(r=>[r.id,r]));
function element(dataset={}){
 const classes=new Set(),attrs=new Map(),listeners={};
 return {dataset,children:[],value:'',hidden:false,textContent:'',title:'',
  classList:{toggle:(x,on)=>on?classes.add(x):classes.delete(x),contains:x=>classes.has(x),remove:(...a)=>a.forEach(x=>classes.delete(x))},
  setAttribute:(k,v)=>attrs.set(k,v),removeAttribute:k=>attrs.delete(k),getAttribute:k=>attrs.get(k),
  addEventListener:(k,fn)=>listeners[k]=fn,fire:(k,event={})=>listeners[k]?.(event),
  append(...children){this.children.push(...children)},replaceChildren(){this.children=[]},
  focus(){this.fire('focus')},dispatchEvent(){},scrollIntoView(){}};
}
const root=element({initialId:rows[0].id}), nodes=new Map(), cells=rows.map(r=>element({scenarioId:r.id})), filters=['family','scale','stakes','system'].map(f=>element({mosaicFilter:f}));
root.querySelector=q=>{if(!nodes.has(q))nodes.set(q,element());return nodes.get(q)};
root.querySelectorAll=q=>q==='[data-scenario-id]'?cells:q==='[data-mosaic-filter]'?filters:[];
root.querySelector('[data-mosaic-data]').textContent=JSON.stringify(data);
root.querySelector('[data-mosaic-i18n]').textContent=JSON.stringify({scenarios:'scénarios',scenarioSingular:'scénario'});
const document={querySelector:()=>root,createElement:()=>element()};
const window={matchMedia:()=>({matches:false}),setTimeout,clearTimeout};
const ctx={document,window,location:{hash:''},CustomEvent:class{},clearTimeout,console};
const js=stripTypeScriptTypes(readFileSync(new URL('../src/scripts/mosaic.ts',import.meta.url),'utf8')).replace(/export\s*\{\s*\}\s*;?\s*$/,'');
vm.runInNewContext(js,ctx);
const get=q=>root.querySelector(q);
assert.equal(get('[data-preview-title]').textContent,rows[0].title);
cells.find(c=>c.dataset.scenarioId==='ksm-hospital-ops').fire('focus');
assert.deepEqual(get('[data-preview-system-list]').children.map(el=>el.children[0].textContent),
 ['HospitalOps','Klinik','Pathos','Orgo','Kor','diK','SemantiK Architect']);
for(const key of ['klinik','pathos']){
 filters[3].value=key;filters[3].fire('change');
 assert.deepEqual(cells.filter(c=>!c.classList.contains('is-filtered-out')).map(c=>c.dataset.scenarioId),['ksm-hospital-ops','ksm-health-continuity']);
}
get('[data-mosaic-reset]').fire('click');
cells.find(c=>c.dataset.scenarioId==='ksm-hospital-ops').fire('focus');
assert.ok(get('[data-preview-koali]').textContent.includes('innu-aimun'));
filters[0].value='education';filters[0].fire('change');
assert.equal(cells.filter(c=>!c.classList.contains('is-filtered-out')).length,3);
filters[3].value='roblox';filters[3].fire('change');
assert.equal(cells.filter(c=>!c.classList.contains('is-filtered-out')).length,1);
assert.match(get('[data-preview-title]').textContent,/primaire/);
get('[data-mosaic-reset]').fire('click');
assert.equal(cells.filter(c=>!c.classList.contains('is-filtered-out')).length,13);
get('[data-mosaic-search]').value='jeremie';get('[data-mosaic-search]').fire('input');
assert.ok(cells.filter(c=>!c.classList.contains('is-filtered-out')).some(c=>c.dataset.scenarioId==='ksm-jeremie'));
get('[data-mosaic-search]').value='zzzzzzzzz';get('[data-mosaic-search]').fire('input');
assert.equal(get('[data-preview-link]').hidden,true);
assert.equal(get('[data-world-no-results]').hidden,false);
get('[data-mosaic-reset]').fire('click');
assert.equal(get('[data-preview-link]').hidden,false);
assert.equal(get('[data-preview-title]').textContent,rows[0].title);
console.log('PASS interaction contract (simulated DOM): focus, system list, combined filters, accent search, empty state and reset.');
