from pathlib import Path
import json,hashlib
UNIVERSE='koali-scenario-mosaic'
VERSION='0.5.0'
ROOT='sha256:675f6a68fe84aef6b88ddbe84140e47f1afbfdbfadd8c3fc49123a7ee0f207f3'
KEYS='ksm-roadworks ksm-ekole ksm-ekole-secondary ksm-university ksm-police-ops ksm-hospital-ops ksm-health-continuity ksm-credentials ksm-vehicle-diagnostics ksm-recipes ksm-math-atlas ksm-news-evidence ksm-jeremie'.split()
EMAIL='ksm-operator@example.test'
def require(condition,message):
    if not condition: raise RuntimeError(message)
def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def write(p,d):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix(p.suffix+'.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n',encoding='utf-8');tmp.replace(p)
def tree(p):
    p=Path(p);require(p.is_dir() and not p.is_symlink(),f'Missing source {p}')
    result={}
    for f in p.rglob('*'):
        require(not f.is_symlink(),f'Symlink refused: {f}')
        if f.is_file(): result[f.relative_to(p).as_posix()]=digest(f)
    return result
def slug(k): return k+'-050'
def validate_projection(p,kw,ow):
    r=read(p/'batch-receipt.json')
    require(r['source_commitment']['digest']==ROOT and r['version']==VERSION and r['runtime_writes'] is False,'Kristal commitment/version mismatch')
    require({k:v for k,v in tree(p).items() if k!='batch-receipt.json'}==r['sha256'],'Projection hash mismatch')
    kroot=p/'Konnaxion_Worlds/universes'/UNIVERSE
    u=read(kroot/'universe.yaml')
    require(u['universe_key']==UNIVERSE and u['pack_version']==VERSION and u['visibility']=='private' and u['relations']==u['subscriptions']==[] and u['metadata']['kristal_collection_commitment']['digest']==ROOT,'Unsafe universe')
    require([x['world_key'] for x in u['worlds']]==KEYS and all(x['visibility']=='private' and x['seed_pack_key']==x['world_key'] and x['seed_version']==VERSION for x in u['worlds']),'Wrong Konnaxion composition')
    require(tree(kroot)==tree(kw/'universes'/UNIVERSE),'Staged Konnaxion bytes differ; no overwrite')
    plans=[]; cases=tasks=0
    for k in KEYS:
        src=p/'Orgo_Worlds/world-packs'/k
        require(tree(src)==tree(ow/'world-packs'/k),f'Staged Orgo bytes differ: {k}')
        w=read(src/'world-pack.json')
        require(w['world']['key']==k and w['world']['synthetic'] is True and w['world']['release']==VERSION and w['target']['organization_key'] is None,'Unsafe Orgo pack')
        checkpoints=[]
        for cp in w['checkpoint_order']:
            rel=w['checkpoints'][cp]['scenario']
            require(rel=='scenarios/'+cp+'.scenario.json' and cp=='T'+str(len(checkpoints)),'Unexpected checkpoint')
            path=src/rel; d=read(path); ops=d['operations']
            require(d['scenario']['synthetic'] is True and d['scenario']['epistemic_status']=='synthetic_demo_fixture' and [op['op'] for op in ops]==['publish_workflow','create_signal','wait_signal'],'Unsafe scenario')
            rules=ops[0]['content']['rules'];require(len(rules)==1,'Wrong rule count')
            a=rules[0]['actions'];m=ops[1]['input']['payload'];topic=k+'-'+cp.lower()
            require(m['world_key']==k and m['universe_key']==UNIVERSE and m['checkpoint']==cp and m['release']==VERSION and m['scenario_topic_ref']==topic and m['synthetic'] is True and m['review_only'] is True and m['kristal_source']['collection_commitment']['digest']==ROOT,'Wrong source/task scope')
            require(a[0]['type']=='CREATE_CASE' and a[0]['input']['metadata']==m and len(a)>1,'Case contract')
            require(ops[1]['input']['source']=='api' and ops[1]['workflow_ref']=='workflow.main' and ops[2]['signal_ref']=='signal.main' and ops[1]['input']['external_reference']==topic+':'+VERSION,'Signal contract')
            refs=[]
            for item in a[1:]:
                inp=item['input'];meta=inp['metadata'];ref=meta['step_ref']
                require(item['type']=='CREATE_TASK' and inp['case_id']=='$case' and set(inp)=={'title','description','label','type','category','case_id','priority','metadata'} and {x:y for x,y in meta.items() if x!='step_ref'}==m and ref.startswith(topic+'-task-'),'Unsafe task')
                refs.append(ref)
            require(len(set(refs))==len(refs),'Duplicated review step')
            checkpoints.append({'checkpoint':cp,'path':str(path.resolve()),'sha256':digest(path),'topic':topic,'title':ops[1]['input']['title'],'steps':refs})
            cases+=1;tasks+=len(refs)
        plans.append({'key':k,'title':w['world']['title'],'slug':slug(k),'checkpoints':checkpoints})
    require((cases,tasks)==(70,153),'Unexpected total')
    return plans
