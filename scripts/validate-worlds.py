from pathlib import Path
import json, hashlib, re, zipfile
R=Path(__file__).resolve().parents[1]
P=R/'integration/native/0.4.1'
worlds=json.loads((R/'src/data/mosaic-worlds.v1.json').read_text(encoding='utf8'))
keys={w['world_key'] for w in worlds}
assert len(worlds)==len(keys)==13
assert [w['order'] for w in worlds]==list(range(1,14))
for w in worlds:
    assert re.fullmatch(r'ksm-[a-z0-9-]+',w['world_key'])
    assert all(w[l]['title'].strip() and w[l]['story'].strip() for l in ('fr','en')) and w['systems']
assert keys=={p.name for p in (P/'Konnaxion_Worlds/universes/koali-scenario-mosaic/worlds').iterdir() if p.is_dir()}
assert keys=={p.name for p in (P/'Orgo_Worlds/world-packs').iterdir() if p.is_dir()}
assert len(list((R/'src/content/archive/scenarios-v2').glob('*/*.md')))==72
assert not (R/'src/content/scenarios').exists() or not list((R/'src/content/scenarios').glob('*/*.md'))
for rel,digest in json.loads((P/'SHA256.json').read_text(encoding='utf8')).items():
    assert hashlib.sha256((P/rel).read_bytes()).hexdigest()==digest,rel
for name,n in [('v1-120-en.zip',120),('v2-36-en-original.zip',36)]:
    with zipfile.ZipFile(R/'docs/archive/corpora'/name) as z:
        assert z.testzip() is None
        assert sum(x.endswith('.md') for x in z.namelist())==n
print('PASS 13 bilingual Worlds, matching Konnaxion/Orgo keys, candidate SHA256, 72 archived V2 texts and two original corpora.')

# KSM 0.5.0: verify the pinned Kristal-derived site view (offline).
import runpy
runpy.run_path(str(R/'integration/kristals/0.5.0/check_site.py'),run_name='__main__')
