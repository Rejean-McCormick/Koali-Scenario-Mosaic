"""Private KSM v9 consumer: no writes, no network, no database, no AI.
Calls the existing pinned Framework reference reader; adds only domain checks.
"""
import hashlib, json, os, re, subprocess
from pathlib import Path
from author import VERSION, UNIVERSE, WORLD_CONTRACT, COLLECTION_CONTRACT, CONTRACT_VERSION, PROFILES, KNOWLEDGE

BASE=Path(__file__).resolve().parent
MAX_BYTES=2_000_000
STATE_PROFILE='kristal.state-commitment/jcs-sha256-v1'
LOGICAL_PROFILE='kristal.logical/jcs-sha256-v1'
def require(value,msg):
    if not value: raise ValueError(msg)
def same(a,b):
    return json.dumps(a,sort_keys=True,ensure_ascii=False,separators=(',',':'))==json.dumps(b,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def strict_pairs(pairs):
    d={}
    for k,v in pairs:
        require(k not in d,'duplicate JSON key: '+k);d[k]=v
    return d
def bad_constant(c): raise ValueError('non-JSON constant '+c)
def safe_file(root,rel):
    root=root.resolve(strict=True)
    p=root/rel
    require(p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root),'unsafe/missing path: '+str(rel))
    require(p.stat().st_size <= MAX_BYTES,'oversize file: '+str(rel))
    return p
def read(root,rel):
    return json.loads(safe_file(root,rel).read_text(encoding='utf-8'),object_pairs_hook=strict_pairs,parse_constant=bad_constant)
def sha(raw): return hashlib.sha256(raw).hexdigest()
def write(path,obj):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def keys(obj,wanted,where):
    require(isinstance(obj,dict) and set(obj)==set(wanted.split()),'unexpected fields: '+where)
def nonempty(s):return isinstance(s,str) and bool(s.strip()) and len(s)<=20_000
def valid_digest(d,profile):
    return isinstance(d,dict) and set(d)=={'profile','digest'} and d['profile']==profile and isinstance(d['digest'],str) and re.fullmatch(r'sha256:[0-9a-f]{64}',d['digest'])
def unique(rows,key,where):
    require(isinstance(rows,list) and all(isinstance(row,dict) and nonempty(row.get(key)) for row in rows),'invalid '+where)
    d={row[key]:row for row in rows};require(len(d)==len(rows),'duplicate '+where);return d
def verify_framework(framework):
    root=framework.resolve(strict=True)
    pin=read(BASE,'framework-pin.json')
    require(safe_file(root,'VERSION').read_text().strip()==pin['version'],'Framework VERSION differs')
    for rel,digest in pin['sha256_lf'].items():
        require(sha(safe_file(root,rel).read_bytes().replace(b'\r\n',b'\n'))==digest,'Framework source pin mismatch: '+rel)
    # No injected Node flags, loader or NODE_PATH. Local code is explicitly pinned.
    return safe_file(root,'reference/js/bin/kristal-ref.mjs')
def native_check(cli,cmd,file,*extra):
    env={k:v for k,v in os.environ.items() if k not in ('NODE_OPTIONS','NODE_PATH')}
    r=subprocess.run(['node',str(cli),cmd,str(file),*map(str,extra)],capture_output=True,encoding='utf-8',errors='strict',timeout=60,env=env)
    require(r.returncode==0,'Framework refused '+str(file)+': '+r.stdout+r.stderr)
    doc=json.loads(r.stdout,object_pairs_hook=strict_pairs,parse_constant=bad_constant)
    require(doc.get('ok') is True,'Framework result invalid: '+str(file));return doc

def native_workspace(root,cli,key,domain,contract,expected):
    require(root.is_dir() and not root.is_symlink(),'missing/symlinked workspace: '+key)
    s_path=safe_file(root,'build/v9/state-snapshot.json')
    state=read(root,'build/v9/state-snapshot.json')
    native_check(cli,'verify-state-v9',s_path)
    expected_id=f'urn:kristal:state:{key}'
    require(state['state_ref']==expected_id and same(state['logical_commitment'],expected),'state does not match exact pin: '+key)
    require(valid_digest(expected,STATE_PROFILE),'invalid state pin')
    require(state['scope']=={'universe':UNIVERSE,'revision':VERSION,'synthetic':True,'visibility':'private','world':None if key==UNIVERSE else key},'invalid state scope: '+key)
    require(state.get('parents')==[] and len(state['members'])==1,'unexpected parent/member set: '+key)
    ws=read(root,'kristal.workspace.json');require(ws['state_ref']==expected_id,'workspace ID mismatch')
    idx=read(root,'canon/state.index.json')
    require(len(idx['canonical_artifacts'])==1 and same(idx['external_references'],state['references']),'state index drift')
    entry=idx['canonical_artifacts'][0]
    lc={'id':contract,'version':CONTRACT_VERSION};aid=expected_id+':'+domain
    require(entry['artifact_id']==aid and entry['logical_contract']==lc and entry['path']=='canon/domain/'+domain+'.json','canonical index contract drift')
    files=list((root/'build/v9/artifacts').glob('*.logical-artifact.json'))
    require(len(files)==1,'ambiguous/missing native artifact: '+key)
    a_path=safe_file(root,files[0].relative_to(root))
    art=read(root,a_path.relative_to(root));native_check(cli,'verify-logical-artifact-v9',a_path)
    require(art['artifact_id']==aid and art['logical_contract']==lc,'native artifact contract mismatch')
    member={k:art[k] for k in ('artifact_id','logical_contract','logical_commitment')}
    require(valid_digest(member['logical_commitment'],LOGICAL_PROFILE) and same(state['members'],[member]),'native member binding mismatch')
    require(same(read(root,entry['path']),art['payload']),'stale build/canonical source mismatch: '+key)
    masks=list((root/'build/v9/materializations').glob('*.materialization.json'))
    require(len(masks)==1,'expected single inline materialization')
    m=read(root,masks[0].relative_to(root));native_check(cli,'verify-materialization-v9',safe_file(root,masks[0].relative_to(root)))
    blob=m['segments'][0]['blob']
    require(same(m['source'],member) and len(m['segments'])==1 and m['profile']=='kristal.materialization/inline-json/1' and blob['digest']=='sha256:'+sha(a_path.read_bytes()) and blob['size']==a_path.stat().st_size,'materialization bytes/member mismatch')
    return art['payload'],state,member

def validate_world(p,key):
    keys(p,'format world_key universe_key revision synthetic visibility classification editorial design actors persona_profiles categories scenes knowledge_links knowledge_gaps execution_policy',key)
    require(p['format']==WORLD_CONTRACT+'/'+CONTRACT_VERSION and p['world_key']==key and p['universe_key']==UNIVERSE and p['revision']==VERSION and p['synthetic'] is True and p['visibility']=='private','world scope/version: '+key)
    c=p['classification'];primary,profiles=PROFILES[key]
    require(c['primary_archetype']==primary and c['usage_profiles']==profiles and c['classification_authority']=='descriptive_only','profile mismatch')
    e=p['editorial'];keys(e,'world_key order fr en systems',key+' editorial')
    require(e['world_key']==key and type(e['order']) is int,'editorial world/order')
    for l in ('fr','en'):
        keys(e[l],'title story','localized story'); require(all(nonempty(x) for x in e[l].values()),'empty locale')
    require(isinstance(e['systems'],list) and e['systems'] and all(nonempty(x) for x in e['systems']),'invalid system list')
    actors=unique(p['actors'],'key','actors'); require(actors and set(p['persona_profiles'])==set(actors),'persona binding')
    for k,a in actors.items():
        keys(a,'key username display_name email role is_ethikos_elite','actor')
        require(k.startswith(key+'-a') and re.fullmatch(r'demo_[a-z0-9_]+',a['username']) and a['email']==a['username']+'@example.test' and a['is_ethikos_elite'] is False,'non-demo actor')
        profile=p['persona_profiles'][k]
        require(profile['persona_type']=='simulated_person' and profile['is_klone'] is True and profile['simulation_eligible'] is True and profile['external_referents']=={'scenario_actor_ref':k} and profile['knowledge_projection']=={'authority':'synthetic_scenario_only'},'unsafe persona')
    cats=unique(p['categories'],'key','categories')
    require(set(cats)=={key},'category key')
    require(isinstance(p['scenes'],list) and 1<=len(p['scenes'])<=20,'scene bounds')
    all_args=set();all_sources=set();all_tasks=set()
    for i,s in enumerate(p['scenes']):
        keys(s,'checkpoint topic contributions reference_material review_tasks authority','scene')
        cp='T'+str(i);topic=s['topic'];tkey=key+'-'+cp.lower()
        require(s['checkpoint']==cp and s['authority']=='synthetic_review_only','checkpoint order/authority')
        keys(topic,'key title description status category','topic')
        require(topic['key']==tkey and topic['category'] in cats and topic['status']=='open' and topic['title'].startswith('[DEMO] '+cp+' — '),'topic binding')
        args=unique(s['contributions'],'key','contributions');require(args and not all_args.intersection(args),'contribution identity')
        all_args.update(args)
        for a in args.values():
            keys(a,'key topic actor side content','argument')
            require(a['topic']==tkey and a['actor'] in actors and a['side'] in ('neutral','pro','con') and nonempty(a['content']),'unbound argument')
        sources=unique(s['reference_material'],'key','sources');require(not all_sources.intersection(sources),'duplicate source')
        all_sources.update(sources)
        for a in sources.values():require(a['argument'] in args,'unbound source')
        tasks=unique(s['review_tasks'],'step_ref','review tasks');require(tasks and not all_tasks.intersection(tasks),'task identity')
        all_tasks.update(tasks)
        for k,t in tasks.items():
            keys(t,'step_ref title description','task')
            require(re.fullmatch(re.escape(tkey)+r'-task-[0-9]{2}',k) and nonempty(t['title']) and nonempty(t['description']),'unbound task')
    return p

def verified_knowledge(public,cli,link,cache):
    keys(link,'slug title state_ref state_logical_commitment surface_digest usage','knowledge link')
    slug=link['slug']
    require(re.fullmatch(r'[a-z0-9-]+',slug) and link['usage']=='context_reference_only_not_evidence_of_scenario_or_authority','unsafe knowledge link')
    require(valid_digest(link['state_logical_commitment'],STATE_PROFILE) and re.fullmatch(r'sha256:[0-9a-f]{64}',link['surface_digest']),'invalid knowledge pin')
    if slug not in cache:
        manifest=read(public,'kristals/'+slug+'/.kristal/sync-manifest.json')
        result=native_check(cli,'verify-hosted-kristal-v10',public,'kristals/'+slug)
        require(result['state_ref']==manifest['state_ref'] and result['surface_digest']==manifest['surface_digest'],'hosted reader/manifest mismatch')
        cache[slug]={k:manifest[k] for k in ('slug','title','state_ref','state_logical_commitment','surface_digest')}
    require(same(cache[slug],{k:link[k] for k in cache[slug]}),'knowledge surface changed: '+slug)
    return {**link,'availability':'verified_hosted_surface_bytes','authority':'context_only'}

def load_collection(framework,knowledge_root,collection=None):
    root=(collection or BASE/'collection').resolve(strict=True)
    cli=verify_framework(framework)
    public=knowledge_root.resolve(strict=True)
    cache={}
    require((root/'worlds').is_dir() and not (root/'worlds').is_symlink() and (root/'worlds').resolve().is_relative_to(root),'unsafe worlds directory')
    release=read(root,'release.json')
    require(release['format']=='koali.scenario-mosaic.collection-release/1' and release['scope']=='private_synthetic_candidate' and release['revision']==VERSION and release['root_state_ref']=='urn:kristal:state:'+UNIVERSE,'release mismatch')
    p,s,member=native_workspace(root/UNIVERSE,cli,UNIVERSE,'collection',COLLECTION_CONTRACT,release['root_commitment'])
    keys(p,'format universe_key revision synthetic visibility primary_archetype worlds default_world relations subscriptions baseline_revision baseline_manifest_sha256','collection')
    require(p['format']==COLLECTION_CONTRACT+'/'+CONTRACT_VERSION and p['universe_key']==UNIVERSE and p['revision']==VERSION and p['synthetic'] is True and p['visibility']=='private' and p['primary_archetype']=='ARK-02' and p['relations']==[] and p['subscriptions']==[],'invalid collection scope')
    ref=unique(p['worlds'],'world_key','world refs')
    require(set(ref)==set(PROFILES) and p['default_world'] in ref and set(x.name for x in (root/'worlds').iterdir())==set(ref),'unexpected/missing World')
    require(same(s['references'],[{k:r[k] for k in ('state_ref','logical_commitment')} for r in p['worlds']]),'federation reference mismatch')
    result=[]
    for i,r in enumerate(p['worlds'],1):
        k=r['world_key'];keys(r,'world_key state_ref logical_commitment','world ref')
        require(r['state_ref']=='urn:kristal:state:'+k,'reference identity')
        payload,state,m=native_workspace(root/'worlds'/k,cli,k,'scenario',WORLD_CONTRACT,r['logical_commitment'])
        validate_world(payload,k);require(payload['editorial']['order']==i,'world order')
        require([x['slug'] for x in payload['knowledge_links']]==KNOWLEDGE[k],'knowledge link set mismatch')
        require(same(state['references'],[{'state_ref':x['state_ref'],'logical_commitment':x['state_logical_commitment']} for x in payload['knowledge_links']]),'external state pin mismatch')
        knowledge=[verified_knowledge(public,cli,x,cache) for x in payload['knowledge_links']]
        result.append({'world':payload,'knowledge':knowledge,'source':{'state_ref':state['state_ref'],'state_commitment':state['logical_commitment'],'artifact_id':m['artifact_id'],'artifact_commitment':m['logical_commitment'],'logical_contract':m['logical_contract'],'collection_commitment':s['logical_commitment'],'source_revision':VERSION}})
    return {'catalog':p,'collection_commitment':s['logical_commitment'],'worlds':result,'verified_knowledge_surfaces':len(cache)}

def create_output(path):
    require(not path.exists(),'projection directory must not already exist: '+str(path))
    path.mkdir(parents=True)
