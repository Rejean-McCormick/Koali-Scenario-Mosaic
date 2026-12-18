"""KSM 0.5.1: terminology-only candidate from immutable 0.5.0.
Uses the installed official Kristal Authoring Kit v9 lifecycle; no publication.
"""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys

VERSION = '0.5.1'
UNIVERSE = 'koali-scenario-mosaic'
WORLD_CONTRACT = 'koali.scenario-mosaic.world'
COLLECTION_CONTRACT = 'koali.scenario-mosaic.collection'
CONTRACT_VERSION = '1.0-candidate'
PROFILES = {
 'ksm-roadworks': ('ARK-15',['PRF-25']),
 'ksm-ekole': ('ARK-15',['PRF-22']),
 'ksm-ekole-secondary': ('ARK-15',['PRF-22']),
 'ksm-university': ('ARK-02',['PRF-06','PRF-22']),
 'ksm-police-ops': ('ARK-04',['PRF-16']),
 'ksm-hospital-ops': ('ARK-04',['PRF-17']),
 'ksm-health-continuity': ('ARK-15',['PRF-18','PRF-13']),
 'ksm-credentials': ('ARK-19',['PRF-24']),
 'ksm-vehicle-diagnostics': ('ARK-08',['PRF-15']),
 'ksm-recipes': ('ARK-05',[]),
 'ksm-math-atlas': ('ARK-03',['PRF-10','PRF-11']),
 'ksm-news-evidence': ('ARK-16',['PRF-21']),
 'ksm-jeremie': ('ARK-15',['PRF-25','PRF-16']),
}

KNOWLEDGE = {
 'ksm-roadworks': ['civilengineering','weather'],
 'ksm-ekole': ['scolqc','education'],
 'ksm-ekole-secondary': ['scolqc','education'],
 'ksm-university': ['education'],
 'ksm-police-ops': ['policeops'],
 'ksm-hospital-ops': ['hospital-ops'],
 'ksm-health-continuity': ['hospital-ops'],
 'ksm-credentials': [],
 'ksm-vehicle-diagnostics': ['vehiclediag'],
 'ksm-recipes': ['recipes'],
 'ksm-math-atlas': ['prime-numbers','logic'],
 'ksm-news-evidence': ['media'],
 'ksm-jeremie': ['policeops','theatre'],
}
KNOWLEDGE_GAPS = {
 'ksm-police-ops': ['Exact current legal rules and jurisdiction not established by this association.'],
 'ksm-jeremie': ['Exact current legal rules and jurisdiction not established by this association.'],
 'ksm-hospital-ops': ['Qualified Innu-aimun written/audio instructions; actual transport and lodging operations.'],
 'ksm-health-continuity': ['Klinik and Pathos native clinical reference surface incomplete in snapshot; no clinical advice.'],
 'ksm-credentials': ['Independent authorized EkoH dossier sources; no FakePlant persona reused.'],
 'ksm-math-atlas': ['Exact Math Atlas proof/attribution Kristal not identified; prime-numbers and logic are context only.'],
 'ksm-news-evidence': ['Independent source verification and editorial decision.'],
}
import copy, shutil

OLD_VERSION = '0.5.0'
FR_TITLE = 'Klinik et Pathos — une médecine augmentée par la connaissance'
EN_TITLE = 'Klinik and Pathos — knowledge-supported medicine'
GAP = KNOWLEDGE_GAPS['ksm-health-continuity'][0]
HEALTH = 'ksm-health-continuity'
HOSPITAL = 'ksm-hospital-ops'

def load(path):
    return json.loads(path.read_text(encoding='utf-8'))

def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def need(condition, detail):
    if not condition:
        raise ValueError(detail)

def rename_editorial(e):
    if e['world_key'] in (HEALTH, HOSPITAL):
        e['systems'] = [x for name in e['systems'] for x in (['Klinik','Pathos'] if name == 'MediKristal' else [name])]
    if e['world_key'] == HEALTH:
        e['fr']['title'], e['en']['title'] = FR_TITLE, EN_TITLE
    return e

def rename_world(payload):
    p = copy.deepcopy(payload)
    p['revision'] = VERSION
    rename_editorial(p['editorial'])
    if p['world_key'] == HEALTH:
        for cat in p['categories']:
            if cat['key'] == HEALTH:
                cat['name'] = FR_TITLE
        p['knowledge_gaps'] = [GAP if 'Medicine/MediKristal' in gap else gap for gap in p['knowledge_gaps']]
    return p

def build(kit, ws):
    script = kit/'tools/kristal.py'
    for command in ('check', 'build-v9', 'check'):
        subprocess.run([sys.executable, str(script), command, str(ws)], check=True,
                       env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'},
                       stdout=subprocess.DEVNULL)
    return load(ws/'build/v9/state-snapshot.json')

def make(previous, kit, output):
    need(not output.exists(), 'Output must be a new directory')
    need((kit/'VERSION').read_text().strip() == '4.0.0-draft.4', 'Wrong authoring kit')
    for rel, digest in load(previous/'site-source-pins.json')['sha256'].items():
        f=previous/rel
        need(f.is_file() and sha(f)==digest, 'Original source pin mismatch: '+rel)
    source=previous/'collection'
    old_catalog=load(source/UNIVERSE/'canon/domain/collection.json')
    need(old_catalog['revision']==OLD_VERSION, 'Wrong source revision')
    shutil.copytree(source, output, ignore=shutil.ignore_patterns('build','__pycache__','*.pyc'))
    refs=[]
    for row in old_catalog['worlds']:
        key=row['world_key']
        ws=output/'worlds'/key
        data=ws/'canon/domain/scenario.json'
        payload=rename_world(load(data))
        write(data,payload)
        w=load(ws/'kristal.workspace.json')
        w['state_scope']['revision']=VERSION
        if key==HEALTH:
            w['title']=FR_TITLE
            w['subject']['label']=FR_TITLE
            readme=ws/'README.md'
            readme.write_text(readme.read_text(encoding='utf8').replace('MediKristal — une médecine augmentée par la connaissance',FR_TITLE),encoding='utf8')
        write(ws/'kristal.workspace.json',w)
        state=build(kit,ws)
        refs.append({'world_key':key,'state_ref':state['state_ref'],'logical_commitment':state['logical_commitment']})
        print('BUILT',key,state['logical_commitment']['digest'],flush=True)
    ws=output/UNIVERSE
    catalog=copy.deepcopy(old_catalog)
    catalog.update(revision=VERSION,worlds=refs)
    write(ws/'canon/domain/collection.json',catalog)
    idx=load(ws/'canon/state.index.json')
    idx['external_references']=[{k:r[k] for k in ('state_ref','logical_commitment')} for r in refs]
    write(ws/'canon/state.index.json',idx)
    w=load(ws/'kristal.workspace.json')
    w['state_scope']['revision']=VERSION
    write(ws/'kristal.workspace.json',w)
    state=build(kit,ws)
    release=load(source/'release.json')
    release.update(revision=VERSION,root_commitment=state['logical_commitment'])
    write(output/'release.json',release)
    print('BUILT federation',state['logical_commitment']['digest'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--previous',type=Path,required=True)
    p.add_argument('--kit',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args()
    make(a.previous.resolve(),a.kit.resolve(),a.output.resolve())
