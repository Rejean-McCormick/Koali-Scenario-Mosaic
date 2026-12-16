import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { getWorldMosaicData, renderWorldMosaic } from '../src/lib/world-mosaic.mjs';
import canonical from '../src/data/mosaic-worlds.v1.json' with {type:'json'};
import metadata from '../src/data/world-mosaic-presentation.v1.json' with {type:'json'};
for (const locale of ['fr','en']){
  const rows=getWorldMosaicData(locale);
  const html=renderWorldMosaic(locale);
  assert.equal(rows.length,13);
  assert.equal(new Set(rows.map(r=>r.id)).size,13);
  assert.equal((html.match(/data-scenario-id=/g)||[]).length,13);
  assert.equal((html.match(/data-territory-id=/g)||[]).length,6);
  assert.equal((html.match(/data-mosaic-filter=/g)||[]).length,4);
  for(const w of canonical){
    const row=rows.find(r=>r.id===w.world_key);
    assert.equal(row.summary,w[locale].story);
    assert.equal(row.title,w[locale].title);
    assert.deepEqual(row.systems.map(s=>s.label),w.systems);
    assert.ok(row.href.endsWith('/'+w.world_key+'/'));
    assert.ok(row.image.src);
    assert.ok(!('urgency' in row)&&!('coordinationGap' in row));
  }
  assert.deepEqual(new Set(rows.map(r=>r.familyId)),new Set(metadata.territories.map(t=>t.key)));
}
const compiled=stripTypeScriptTypes(readFileSync(new URL('../src/scripts/mosaic.ts',import.meta.url),'utf8')).replace(/export\s*\{\s*\}\s*;?\s*$/,'');
new Function(compiled); // JS syntax qualification, not an execution or browser test.
const route=readFileSync(new URL('../src/pages/[lang]/worlds/index.astro',import.meta.url),'utf8');
assert.match(route,/<WorldMosaic\s/);
const archive=readFileSync(new URL('../src/pages/[lang]/archive/index.astro',import.meta.url),'utf8');
assert.match(archive,/<ScenarioMosaic\s/);
console.log('PASS dashboard: 13 Worlds FR/EN; exact canonical narratives and systems; 6 territories; 4 filters; original archive route; shared interaction JS syntax.');
