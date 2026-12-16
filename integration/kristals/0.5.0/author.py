"""Reproducible authoring of KSM 0.5.0 from the admitted 0.4.1 *candidate*.
Uses the installed official Kristal Authoring Kit v9 lifecycle; no publication.
"""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys

VERSION = '0.5.0'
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
 'ksm-health-continuity': ['Medicine/MediKristal native clinical reference surface incomplete in snapshot; no clinical advice.'],
 'ksm-credentials': ['Independent authorized EkoH dossier sources; no FakePlant persona reused.'],
 'ksm-math-atlas': ['Exact Math Atlas proof/attribution Kristal not identified; prime-numbers and logic are context only.'],
 'ksm-news-evidence': ['Independent source verification and editorial decision.'],
}
def knowledge_pins(public,framework):
    index=load(public/'kristals/index.json')
    rows={r['slug']:r for r in index['kristals']}
    cli=framework/'reference/js/bin/kristal-ref.mjs'
    out={}
    for slug in sorted(set(sum(KNOWLEDGE.values(),[]))):
        r=rows[slug];m=load(public/'kristals'/slug/'.kristal/sync-manifest.json')
        check=subprocess.run(['node',str(cli),'verify-hosted-kristal-v10',str(public),'kristals/'+slug],capture_output=True,encoding='utf-8',timeout=60)
        need(check.returncode==0 and json.loads(check.stdout)['ok'] is True,'hosted surface invalid '+slug)
        need(all(r[k]==m[k] for k in ('slug','title','state_ref','state_logical_commitment','surface_digest')),'index/manifest disagreement '+slug)
        out[slug]={k:m[k] for k in ('slug','title','state_ref','state_logical_commitment','surface_digest')}
        out[slug]['usage']='context_reference_only_not_evidence_of_scenario_or_authority'
    return out

def load(path): return json.loads(path.read_text(encoding='utf-8'))
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()
def need(condition,detail):
    if not condition: raise ValueError(detail)
def run(kit,*args):
    p=subprocess.run([sys.executable,str(kit/'tools/kristal.py'),*map(str,args)],cwd=kit,
                     env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8'},
                     capture_output=True,text=True,encoding='utf-8')
    if p.returncode: raise RuntimeError('Kit: '+' '.join(map(str,args))+'\n'+p.stdout+p.stderr)
    return p.stdout

def init(kit,ark,ws,key,title,classification):
    run(kit,'init',ws,'--slug',key,'--title',title)
    profile=classification['usage_profiles']
    args=['classify',ws,'--organization',classification['organization']]
    if profile:
        args+=['--arketype-dir',ark,'--usage',profile[0]]
    else:
        args+=['--archetype',classification['primary_archetype'],'--arketype-version','1.6.0']
    run(kit,*args)
    info=load(ws/'kristal.workspace.json')
    need(info['classification']['primary_archetype']==classification['primary_archetype'],'Arketype primary mismatch:'+key)
    info['status']='building'
    info['semantic_ownership']={'owns':['synthetic scenario design and its explicitly fictional records'],
      'does_not_own':['external reference knowledge, clinical/legal authority, real identity, scores, operational records']}
    info['native_model']['kind']='ksm_scenario_collection' if key==UNIVERSE else 'ksm_scenario_blueprint'
    info['state_scope']={'universe':UNIVERSE,'revision':VERSION,'synthetic':True,'visibility':'private','world':key if key!=UNIVERSE else None}
    # Keep build/v9 candidate read artifacts versionable; no release or activation.
    with (ws/'.gitignore').open('a',encoding='utf-8') as f:
        f.write('\n# Mosaic candidate native read surface (not published)\n!build/v9/\n!build/v9/**\n')
    write(ws/'kristal.workspace.json',info)

def register(kit,ws,domain,contract,payload):
    rel='canon/domain/'+domain+'.json'
    write(ws/rel,payload)
    run(kit,'register-artifact',ws,'--file',rel,'--artifact-id',f'urn:kristal:state:{ws.name}:{domain}',
        '--contract-id',contract,'--contract-version',CONTRACT_VERSION)
def build(kit,ws):
    run(kit,'build-v9',ws)
    run(kit,'check',ws)
    return load(ws/'build/v9/state-snapshot.json')

def make(baseline,kit,ark,public,framework,out):
    need(not out.exists(),'output must be new')
    manifest=load(baseline/'SHA256.json')
    for rel,digest in manifest.items(): need(sha(baseline/rel)==digest,'baseline SHA: '+rel)
    ed=load(baseline/'editorial-design.json')['worlds']
    need({w['world_key'] for w in ed}==set(PROFILES) and len(ed)==13,'baseline collection')
    ix=load(ark/'inventaires/profils-usage.json')['profiles']
    by={p['id']:p for p in ix}
    archetypes={load(p)['id']:load(p)['slug'] for p in (ark/'archetypes').glob('*.json')}
    pins=knowledge_pins(public,framework)
    out.mkdir(parents=True)
    refs=[]
    for row in ed:
        key=row['world_key']; primary,profiles=PROFILES[key]
        if profiles: need(by[profiles[0]]['primary_archetype']==archetypes[primary],'profile mismatch '+key)
        supporting=['ARK-14']
        for profile in profiles:
            for slug in [by[profile]['primary_archetype'],*by[profile]['supporting_archetypes']]:
                aid=next(a for a,s in archetypes.items() if s==slug)
                if aid!=primary and aid not in supporting:supporting.append(aid)
        if key=='ksm-recipes':supporting.append('ARK-04')
        classification={'primary_archetype':primary,'usage_profiles':profiles,
          'supporting_archetypes':supporting,'organization':'hybrid' if primary=='ARK-15' else 'single',
          'assembly':by[profiles[0]]['assemblage_reference'] if profiles else 'livre-recettes',
          'classification_authority':'descriptive_only'}
        seed=load(baseline/'Konnaxion_Worlds/universes'/UNIVERSE/'worlds'/key/'scenarios/mosaic.json')
        op=baseline/'Orgo_Worlds/world-packs'/key; pack=load(op/'world-pack.json')
        need(seed['schema_version']=='ethikos-demo-scenario/v3' and seed['scenario_key']==key and seed['metadata']['simulation_only'] is True,'unexpected seed')
        for field in ('stances','consultations','consultation_votes','impact_items','ekoh_profiles','consultation_relevance','topic_relevance','reading_exclusions'):need(seed[field]==[],'nonempty baseline field: '+field)
        scenes=[]; used_args=[];used_sources=[]
        for cp,topic in zip(pack['checkpoint_order'],seed['topics'],strict=True):
            need(topic['key']==key+'-'+cp.lower(),'checkpoint binding mismatch')
            f=load(op/pack['checkpoints'][cp]['scenario'])
            ops=f['operations']
            need([o['op'] for o in ops]==['publish_workflow','create_signal','wait_signal'],'operation variation')
            actions=ops[0]['content']['rules'][0]['actions']
            need(actions[0]['type']=='CREATE_CASE' and all(a['type']=='CREATE_TASK' for a in actions[1:]),'action variation')
            contributions=[a for a in seed['arguments'] if a['topic']==topic['key']]
            sources=[a for a in seed['argument_sources'] if a['argument'] in {b['key'] for b in contributions}]
            used_args.extend(contributions);used_sources.extend(sources)
            prefix=f'[{key}/{cp}] '
            tasks=[]
            for a in actions[1:]:
                x=a['input'];need(x['title'].startswith(prefix),'task title prefix')
                tasks.append({'step_ref':x['metadata']['step_ref'],'title':x['title'][len(prefix):],'description':x['description']})
            scenes.append({'checkpoint':cp,'topic':topic,'contributions':contributions,'reference_material':sources,
                           'review_tasks':tasks,'authority':'synthetic_review_only'})
        need(sorted(a['key'] for a in used_args)==sorted(a['key'] for a in seed['arguments']),'lost contribution')
        need(sorted(a['key'] for a in used_sources)==sorted(a['key'] for a in seed['argument_sources']),'lost source')
        payload={'format':WORLD_CONTRACT+'/'+CONTRACT_VERSION,'world_key':key,'universe_key':UNIVERSE,'revision':VERSION,
                 'synthetic':True,'visibility':'private','classification':classification,
                 'editorial':{k:v for k,v in row.items() if k!='native'},'design':row['native'],
                 'actors':seed['actors'],'persona_profiles':seed['metadata']['actor_profiles'],
                 'categories':seed['categories'],'scenes':scenes,
                 'knowledge_links':[pins[x] for x in KNOWLEDGE[key]],
                 'knowledge_gaps':KNOWLEDGE_GAPS.get(key,[]),
                 'execution_policy':'independent review checkpoints; no automatic runtime assignment, publication or authority'}
        ws=out/'worlds'/key
        init(kit,ark,ws,key,row['fr']['title'],classification)
        register(kit,ws,'scenario',WORLD_CONTRACT,payload)
        for link in payload['knowledge_links']:
            run(kit,'add-reference',ws,'--kind','state','--id',link['state_ref'],
                '--digest',link['state_logical_commitment']['digest'],'--commitment-profile',link['state_logical_commitment']['profile'])
        state=build(kit,ws)
        refs.append({'world_key':key,'state_ref':state['state_ref'],'logical_commitment':state['logical_commitment']})
        print('AUTHORED',key,primary,','.join(profiles) or 'livre-recettes',state['logical_commitment']['digest'][:23],flush=True)
    ws=out/UNIVERSE
    c={'primary_archetype':'ARK-02','usage_profiles':[],'organization':'federation'}
    init(kit,ark,ws,UNIVERSE,'Koali Scenario Mosaic — 13 Worlds',c)
    payload={'format':COLLECTION_CONTRACT+'/'+CONTRACT_VERSION,'universe_key':UNIVERSE,'revision':VERSION,
        'synthetic':True,'visibility':'private','primary_archetype':'ARK-02',
        'worlds':refs,'default_world':refs[0]['world_key'],'relations':[],'subscriptions':[],
        'baseline_revision':'0.4.1','baseline_manifest_sha256':sha(baseline/'SHA256.json')}
    register(kit,ws,'collection',COLLECTION_CONTRACT,payload)
    for ref in refs:
        run(kit,'add-reference',ws,'--kind','state','--id',ref['state_ref'],
            '--digest',ref['logical_commitment']['digest'],'--commitment-profile',ref['logical_commitment']['profile'])
    root=build(kit,ws)
    write(out/'release.json',{'format':'koali.scenario-mosaic.collection-release/1','revision':VERSION,
         'scope':'private_synthetic_candidate','root_state_ref':root['state_ref'],'root_commitment':root['logical_commitment'],
         'kit_version':(kit/'VERSION').read_text().strip(),'arketype_version':'1.6.0'})
    print('AUTHORED federation:',root['logical_commitment']['digest'],flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--baseline',type=Path,required=True);p.add_argument('--kit',type=Path,required=True);p.add_argument('--arketype',type=Path,required=True);p.add_argument('--public',type=Path,required=True);p.add_argument('--framework',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();make(a.baseline.resolve(),a.kit.resolve(),a.arketype.resolve(),a.public.resolve(),a.framework.resolve(),a.output.resolve())
