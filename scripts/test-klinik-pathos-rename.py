"""Offline regression for the two scenario presentation names."""
from pathlib import Path
import hashlib
import importlib.util
import json
import re

R=Path(__file__).resolve().parents[1]
def read(path):return json.loads(path.read_text(encoding='utf8'))
worlds=read(R/'src/data/mosaic-worlds.v1.json')
alignment=read(R/'src/data/ksm-scenario-alignment.v1.json')
by={w['world_key']:w for w in worlds}
assert len(by)==13
old=re.compile('medi'+'kristal',re.I)
for key in ('ksm-health-continuity','ksm-hospital-ops'):
    w=by[key]
    assert 'Klinik' in w['systems'] and 'Pathos' in w['systems']
    assert not old.search(json.dumps(w))
    row=next(x for x in alignment['worlds'] if x['world_key']==key)
    assert not old.search(json.dumps(row))
    assert 'Rejean-McCormick/Klinik' in [x['repo'] for x in row['apps']]
    assert all(row['title'][lang]==w[lang]['title'] for lang in ('fr','en'))
assert by['ksm-health-continuity']['fr']['title'].startswith('Klinik et Pathos')
assert by['ksm-health-continuity']['en']['title'].startswith('Klinik and Pathos')
for f in (R/'preview').rglob('*.html'):
    assert not old.search(f.read_text(encoding='utf8')),f
live=R/'integration/runtime/0.9.0'
for name,digest in read(live.parent/'0.10.0/dependencies.json').items():
    assert hashlib.sha256((live/name).read_bytes()).hexdigest()==digest
spec=importlib.util.spec_from_file_location('editorial',live/'Live-Editorial.py')
mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
before=read(live/'storyboard.json')
after=mod.current_story(before,worlds)
for b,a in zip(before,after,strict=True):
    assert b['world_key']==a['world_key'] and b['checkpoints']==a['checkpoints']
    if b['world_key'] not in mod.TARGETS:assert a==b
    else:assert not old.search(json.dumps(a))
assert sum(len(w['checkpoints']) for w in after)==70
assert sum(len(c['tasks']) for w in after for c in w['checkpoints'])==153
try:mod.current_story(before,list(reversed(worlds)))
except ValueError:pass
else:raise AssertionError('Changed runtime world order accepted')
print('PASS: two affected Worlds, FR/EN, old native runtime pins, 70 checkpoints and 153 task references.')
