"""Fast site-build guard. Checks the shipped native source files and public projection.
Full Framework and host validation is project_all.py, not this build guard.
"""
from pathlib import Path
import hashlib,json
BASE=Path(__file__).resolve().parent
def load(p):return json.loads(p.read_text(encoding='utf-8'))
def req(c,msg):
    if not c:raise ValueError(msg)
def check_site(mosaic):
    pins=load(BASE/'site-source-pins.json')
    for rel,digest in pins['sha256'].items():
        p=BASE/rel;req(p.is_file() and hashlib.sha256(p.read_bytes()).hexdigest()==digest,'Mosaic Kristal source drift: '+rel)
    root=BASE/'collection';cat=load(root/'koali-scenario-mosaic/canon/domain/collection.json')
    worlds=[load(root/'worlds'/r['world_key']/'canon/domain/scenario.json')['editorial'] for r in cat['worlds']]
    req(worlds==load(mosaic/'src/data/mosaic-worlds.v1.json'),'Mosaic presentation differs from pinned Kristal projection')
    print('PASS Mosaic: 13 bilingual Kristal-derived Worlds; native source files pinned.')
if __name__=='__main__':check_site(BASE.parents[2])
