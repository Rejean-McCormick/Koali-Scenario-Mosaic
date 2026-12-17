"""KSM 0.7: isolated binding, tenant-local IK workflows, explicit native start."""
import argparse, datetime, hashlib, html, http.client, json, os, re, subprocess, sys, time, uuid
from pathlib import Path
from urllib.parse import urlencode
from contract import KEYS, ROOT, UNIVERSE, VERSION, EMAIL, require, read, write, digest

HERE=Path(__file__).resolve().parent
OLD=HERE.parent/'0.6.0'/'data'
DATA=HERE/'data'
def now(): return datetime.datetime.now(datetime.timezone.utc).isoformat()
def log(s): print(s,flush=True)
def run(args,cwd,env=None,input=None):
    r=subprocess.run([str(a) for a in args],cwd=cwd,env=env,input=input,capture_output=True,encoding='utf-8',errors='replace')
    if r.returncode:
        detail=(r.stderr or r.stdout)[-2200:]
        for name in ('KSM_NATIVE_TOKEN','KSM_PASSWORD'):
            value=(env or {}).get(name)
            if value: detail=detail.replace(value,'[redacted]')
        raise RuntimeError(f'Native command failed ({r.returncode}): {Path(str(args[0])).name}\n{detail}')
    return r.stdout
def marker(s):
    rows=[x[9:] for x in s.splitlines() if x.startswith('KSM_JSON ')]
    require(len(rows)==1,'Missing native receipt')
    return json.loads(rows[0])
def canonical(v): return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def uuidstr(x):
    require(isinstance(x,str) and str(uuid.UUID(x))==x,'Invalid native UUID')
    return x
def scope_for(w, cp):
    return {'universe_key':UNIVERSE,'world_key':w['key'],'release_id':str(w['release_id']),'organization_id':w['organization_id'],'checkpoint':cp['checkpoint'],'topic_id':str(cp['topic_id']),'case_id':cp['case_id'],'action':'start_synthetic_review'}
def workflow(w,route):
    return {'rules':[{'id':'ksm_070_'+cp['checkpoint'].lower(),'enabled':True,
          'match':{'source':'API','type':route['type'],'category':route['category'],'severity':route['severity'],'labelPrefix':route['label'],'metadata':{'execution_scope':scope_for(w,cp),'source':{'system':'konnaxion','world':w['key'],'release':str(w['release'])},'target':{'system':'orgo','organization':w['organization_id'],'world':w['key']}}},
          'actions':[{'type':'UPDATE_TASK','target':t['id'],'input':{'status':'IN_PROGRESS','reason':'KSM: explicit synthetic review start via native Interaction Kernel'}} for t in cp['tasks']]} for cp in w['checkpoints']]}
def stage_status(cps, i):
    statuses=[t['status'] for t in cps[i]['tasks']]
    if all(x=='COMPLETED' for x in statuses):return 'Terminé'
    if any(x in ('FAILED','CANCELLED','ON_HOLD','ESCALATED') for x in statuses):return 'À examiner'
    if any(x!='PENDING' for x in statuses):return 'En cours'
    if all(all(t['status']=='COMPLETED' for t in c['tasks']) for c in cps[:i]):return 'Prêt'
    return 'Attente des étapes précédentes'

class Api:
    def __init__(self,port,w,secret):
        self.port=port; self.world=w; self.secret=secret; self.token=''
    def request(self,path,method='GET',data=None,idem=None):
        # Closed local API surface; no redirects, no external APIs.
        bare=path.split('?',1)[0]
        ok=(method=='GET' and re.fullmatch(r'auth/me|organizations|workflows|cases|tasks|signals/[0-9a-f-]+',bare)) or (method=='POST' and re.fullmatch(r'auth/login|auth/logout|workflows/[a-z0-9_-]+/versions|workflow-versions/[0-9a-f-]+/simulate',bare))
        require(ok,'Unexpected native API operation')
        headers={'Accept':'application/json','Content-Type':'application/json','X-Orgo-World-Key':self.world['key']}
        if self.token:headers['Authorization']='Bearer '+self.token
        if idem:headers['Idempotency-Key']=idem
        c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=45)
        try:
            c.request(method,'/api/v3/'+path,None if data is None else canonical(data).encode('utf-8'),headers)
            r=c.getresponse(); raw=r.read(16*1024*1024); status=r.status
        finally:c.close()
        try:result=json.loads(raw)
        except ValueError:raise RuntimeError(f'{method} {bare}: HTTP {status} not JSON')
        require(200<=status<300 and result.get('ok') is not False, f'{method} {bare}: HTTP {status} / {str((result.get("error") or {}).get("code",""))[:100]}')
        return result['data'] if result.get('ok') is True else result
    def __enter__(self):
        self.token=self.request('auth/login','POST',{'organization':self.world['slug'],'email':EMAIL,'password':self.secret})['token']
        try:
            me=self.request('auth/me'); orgs=self.request('organizations')
            require(me['organizationId']==self.world['organization_id'] and len(orgs)==1 and orgs[0]['slug']==self.world['slug'] and orgs[0]['id']==self.world['organization_id'],'Unexpected authenticated organization')
        except Exception:
            self.__exit__(None,None,None);raise
        return self
    def __exit__(self,*_):
        if self.token:
            try:self.request('auth/logout','POST')
            except Exception:log('WARNING: local session logout unavailable')
            self.token=''
    def items(self,name):
        d=self.request(name+'?'+urlencode({'limit':100,'offset':0}))
        require(len(d['items'])==d['total'],'Unexpected pagination')
        return d['items']

def bindings(a,native):
    receipt=read(OLD/'final-receipt.json')
    require(receipt['universe']==UNIVERSE and receipt['version']==VERSION and receipt['root']==ROOT and receipt['case_count']==70 and receipt['task_count']==153 and receipt['other_registry_unchanged'] is True,'0.6.0 final receipt missing/unqualified')
    rworlds={w['key']:w for w in receipt['worlds']}
    nworlds={w['key']:w for w in native['target']}
    require(set(rworlds)==set(nworlds)==set(KEYS),'Incorrect 13-world registry')
    require(set(receipt['orgo_orgs'])=={k+'-050' for k in KEYS} and len(set(receipt['orgo_orgs'].values()))==13,'Incorrect 13-tenant registry')
    worlds=[]; seen=set()
    for k in KEYS:
        rw=rworlds[k]; nw=nworlds[k]; slug=k+'-050'; org=uuidstr(receipt['orgo_orgs'][slug])
        require(nw['state']==rw['state']=='current' and all(nw[f]==rw[f] for f in ('id','release_id','release','checksum','content')),'Native current release/contents changed: '+k)
        plan=read(OLD/'plans'/f'{k}.json'); rec=read(OLD/'receipts'/f'{k}.json')
        require(plan['key']==rec['world']==k and plan['slug']==rec['organization']==slug and rec['organization_id']==org and rec['verified_at'],'Incorrect tenant receipt: '+k)
        src=a.orgo_worlds/'world-packs'/k
        wp=read(src/'world-pack.json')
        require(wp['world']['key']==k and wp['world']['synthetic'] is True and wp['world']['release']==VERSION and wp['target']['organization_key'] is None,'Wrong source pack')
        require([p['checkpoint'] for p in plan['checkpoints']]==wp['checkpoint_order'] and set(rec['checkpoints'])==set(wp['checkpoint_order']),'Checkpoint order mismatch')
        cps=[]
        for i,p in enumerate(plan['checkpoints']):
            cp=p['checkpoint']; x=rec['checkpoints'][cp]; topic=k+'-'+cp.lower()
            require(cp=='T'+str(i) and p['topic']==topic and wp['checkpoints'][cp]['scenario']=='scenarios/'+cp+'.scenario.json','Invalid checkpoint ref')
            path=src/'scenarios'/f'{cp}.scenario.json'
            require(digest(path)==p['sha256'],'Original staged scenario changed: '+topic)
            ops=read(path)['operations']; meta=ops[1]['input']['payload']; actions=ops[0]['content']['rules'][0]['actions']
            require(meta['synthetic'] is True and meta['review_only'] is True and meta['universe_key']==UNIVERSE and meta['world_key']==k and meta['scenario_topic_ref']==topic and meta['kristal_source']['collection_commitment']['digest']==ROOT,'Unsafe scenario metadata')
            require(ops[1]['input']['title']==p['title'] and [t['type'] for t in actions]==['CREATE_CASE']+['CREATE_TASK']*len(p['steps']),'Original actions changed')
            tasks=x['tasks']
            require(sorted(t['step'] for t in tasks)==sorted(p['steps'])==sorted(z['input']['metadata']['step_ref'] for z in actions[1:]),'Task refs differ')
            for q in [x['case_id'],x['signal_id']]+[t['id'] for t in tasks]:
                uuidstr(q);require(q not in seen,'Duplicate native ID');seen.add(q)
            # Topic title from source Konnaxion scenario, independent of Orgo title.
            cps.append({'checkpoint':cp,'topic':topic,'topic_id':nw['content']['topics'][topic],'title':p['title'],'case_id':x['case_id'],'signal_id':x['signal_id'],'tasks':tasks})
        worlds.append({'key':k,'title':plan['title'],'slug':slug,'organization_id':org,'world_id':nw['id'],'release_id':nw['release_id'],'release':nw['release'],'checksum':nw['checksum'],'checkpoints':cps})
    require(sum(len(w['checkpoints']) for w in worlds)==70 and sum(len(c['tasks']) for w in worlds for c in w['checkpoints'])==153,'Count mismatch')
    return worlds

def refresh(api,w):
    cases=api.items('cases'); tasks=api.items('tasks')
    expected={c['case_id']:c for c in w['checkpoints']}
    require(set(c['case_id'] for c in cases)==set(expected) and len(cases)==len(expected),'Unexpected native cases')
    actualtasks={t['task_id']:t for t in tasks}
    require(set(actualtasks)=={t['id'] for c in w['checkpoints'] for t in c['tasks']} and len(tasks)==len(actualtasks),'Unexpected native tasks')
    def checkmeta(d,c):
        m=d['metadata'];require(d['organization_id']==w['organization_id'] and m['synthetic'] is True and m['review_only'] is True and m['universe_key']==UNIVERSE and m['world_key']==w['key'] and m['scenario_topic_ref']==c['topic'],'Native work scope mismatch')
    for row in cases:
        cp=expected[row['case_id']];checkmeta(row,cp);require(row['title']==cp['title'],'Native case title mismatch')
        cp['case_status']=row['status']
        s=api.request('signals/'+cp['signal_id'])
        require(s['status']=='PROCESSED' and s['organization_id']==w['organization_id'] and s['case_id']==cp['case_id'] and s['external_reference']==cp['topic']+':0.5.0','Prior native checkpoint not verified')
        for t in cp['tasks']:
            actual=actualtasks[t['id']];checkmeta(actual,cp)
            require(actual['case_id']==cp['case_id'] and actual['metadata']['step_ref']==t['step'],'Native task linkage mismatch')
            t['status']=actual['status'];t['title']=actual['title']
    return w

def workflow_binding(api,w,route,apply):
    if not route['code']:return {'state':'blocked','reason':'Orgo native decision workflow code not configured'}
    code=route['code']; body=workflow(w,route); rows=api.request('workflows')
    require(len(rows)<100,'Workflow inventory truncated; inspect')
    matches=[r for r in rows if r['code']==code]
    require(len(matches)<=1,'Duplicate native workflow code')
    if matches:
        row=matches[0];require(row['organization_id']==w['organization_id'] and row['is_active'] and len(row['versions'])==1 and row['versions'][0]['content']==body,'Existing workflow differs; NO overwrite: '+w['key'])
        version=row['versions'][0]
    elif apply:
        idem='ksm-070-workflow-'+hashlib.sha256(canonical(body).encode()).hexdigest()
        version=api.request('workflows/'+code+'/versions','POST',body,idem)
        require(version['content']==body,'Published workflow differs')
    else:return {'state':'planned','code':code,'rules':len(body['rules'])}
    vid=uuidstr(version['id'])
    # Native simulation: every exact checkpoint yields only its own task IDs.
    for r in body['rules']:
        ctx={'source':'API','type':route['type'],'category':route['category'],'severity':route['severity'],'label':route['label'],'metadata':r['match']['metadata']}
        sim=api.request('workflow-versions/'+vid+'/simulate','POST',ctx)
        require([x['action'] for x in sim['actions']]==r['actions'],'Native simulation action mismatch')
        ctx['metadata']={**ctx['metadata'],'execution_scope':{**ctx['metadata']['execution_scope'],'world_key':'other-universe'}}
        sim=api.request('workflow-versions/'+vid+'/simulate','POST',ctx)
        require(sim['actions']==[],'Foreign scope triggered actions')
    return {'state':'verified','code':code,'version_id':vid,'rules':len(body['rules'])}

def render(worlds,route,webport,kxport):
    e=lambda v:html.escape(str(v),quote=True)
    rows=[]
    for w in worlds:
        count=sum(len(c['tasks']) for c in w['checkpoints']); done=sum(t['status']=='COMPLETED' for c in w['checkpoints'] for t in c['tasks'])
        kx=f'http://127.0.0.1:{kxport}/u/{UNIVERSE}/w/{w["key"]}/ethikos/deliberate'
        content=[]
        for i,c in enumerate(w['checkpoints']):
            st=stage_status(w['checkpoints'],i)
            tasks=''.join('<li>'+e(t['title'])+' <small>'+e(t['status'])+'</small></li>' for t in c['tasks'])
            content.append(f'<details><summary>{e(c["checkpoint"])} · {e(c["title"])} <b>{e(st)}</b></summary><p><a href="{kx}/{e(c["topic_id"])}?sidebar=ethikos">Discussion</a> · <a href="http://127.0.0.1:{webport}/cases/{e(c["case_id"])}">Dossier Orgo</a></p><ul>{tasks}</ul></details>')
        rows.append(f'<article><h2>{e(w["title"])}</h2><p>{done}/{count} tâches terminées · IK : {e(w["workflow"]["state"])}</p><progress value="{done}" max="{count}"></progress><p><a href="{kx}/elite">World Konnaxion</a> · Orgo : <code>{e(w["slug"])}</code></p>{"".join(content)}</article>')
    total=sum(t['status']=='COMPLETED' for w in worlds for c in w['checkpoints'] for t in c['tasks'])
    doc=f'''<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>KSM — intégration native</title><style>*{{box-sizing:border-box}}body{{margin:0;background:#121b27;color:#eef3f8;font:15px system-ui}}header,main{{max-width:1450px;margin:auto;padding:24px}}h1{{margin:0;font-size:32px}}h2{{font-size:19px;margin-top:0}}section{{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px}}article{{background:#1a293b;border:1px solid #3e5267;border-radius:14px;padding:20px}}a{{color:#93d6ff}}small{{color:#b5c5d9}}summary{{cursor:pointer;padding:10px 0;border-bottom:1px solid #33475b}}summary b{{display:block;color:#b9dcb7;font-size:12px;margin:4px 0}}progress{{width:100%;accent-color:#74c4ad}}code{{overflow-wrap:anywhere}}</style><header><a href="http://localhost:4321">Mosaïque originale</a><h1>Un univers · 13 Worlds</h1><p>70 dossiers · {total}/153 tâches terminées · lecture native {e(now())}</p><p>Simulation uniquement. Le retour automatique IK n'est pas activé par ce pack. Pour rafraîchir, relancer Refresh-KSM.ps1. Se connecter au bon tenant Orgo avant d'ouvrir un dossier.</p></header><main><section>{"".join(rows)}</section></main></html>'''
    d=DATA/'public-local';d.mkdir(parents=True,exist_ok=True);(d/'index.html').write_text(doc,encoding='utf-8')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--konnaxion',type=Path,required=True);p.add_argument('--konnaxion-worlds',type=Path,required=True);p.add_argument('--orgo',type=Path,required=True);p.add_argument('--orgo-worlds',type=Path,required=True)
    p.add_argument('--mode',choices=['refresh','prepare','start'],default='refresh');p.add_argument('--world',choices=KEYS);p.add_argument('--checkpoint');p.add_argument('--kx-port',type=int,default=21130)
    a=p.parse_args()
    require((a.mode=='start' and a.world and a.checkpoint) or (a.mode!='start' and not a.world and not a.checkpoint),'Start requires World + checkpoint')
    for k in ('konnaxion','konnaxion_worlds','orgo','orgo_worlds'):setattr(a,k,getattr(a,k).resolve(strict=True))
    secret=os.environ.pop('KSM_PASSWORD','');require(len(secret)>=12,'Missing local credential')
    env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONDONTWRITEBYTECODE':'1'}
    backend=a.konnaxion/'backend'; py=backend/'.venv/Scripts/python.exe';require(py.is_file(),'Missing native Konnaxion venv')
    def shell(script,extra={}):
        cmd=f'exec(compile(open({str(HERE/script)!r},encoding="utf-8").read(),{script!r},"exec"))'
        return marker(run([py,backend/'manage.py','shell','--settings=config.settings.local','-c',cmd],backend,{**env,**extra}))
    def docker(args,input=None):return run(['docker','compose',*args],a.orgo,env,input)
    def port(service,num):
        m=re.fullmatch(r'127\.0\.0\.1:(\d+)',docker(['port',service,str(num)]).strip());require(m,'Orgo port must be loopback only')
        return int(m[1])
    require({'api','worker','postgres','web'}<=set(docker(['ps','--services','--status','running']).split()),'Start existing Orgo stack normally; this pack never restarts it')
    apiport=port('api',4000);webport=port('web',3000)
    r=marker(docker(['exec','-T','api','node','-'],'''const e=process.env; console.log('KSM_JSON '+JSON.stringify({code:(e.KONNAXION_DECISION_WORKFLOW_CODE||'').trim(),label:(e.KONNAXION_DECISION_LABEL||'').trim(),type:(e.KONNAXION_DECISION_TYPE||'governance_decision').trim(),category:(e.KONNAXION_DECISION_CATEGORY||'request').trim(),severity:(e.KONNAXION_DECISION_SEVERITY||'MODERATE').trim()}));'''))
    if r['code']:
        require(re.fullmatch(r'[a-z0-9][a-z0-9_-]{0,99}',r['code']) and re.fullmatch(r'[1-9]\d*\.[1-9][1-5](?:\.[A-Za-z0-9]+)*',r['label']) and r['category'] in ('request','incident','update','report','distribution') and r['severity'] in ('MINOR','MODERATE','MAJOR','CRITICAL'),'Invalid native IK route configuration')
    native=shell('kx_inspect.py',{'KSM_KEYS':json.dumps(KEYS),'KSM_KX_WORLDS':str(a.konnaxion_worlds)})
    journal=read(OLD/'journal.json')
    fp=journal['fingerprint']
    require(fp['kx_host']==native['host'] and fp['kx_db']==native['db'] and fp['apiport']==apiport and fp['webport']==webport and fp['root']==ROOT,'Runtime target differs from 0.6.0 journal; inspect before activation')
    worlds=bindings(a,native)
    log('PASS exact existing 13 CURRENT Worlds / 70 topics / 13 isolated organizations')
    DATA.mkdir(exist_ok=True)
    # OS process lock; no stale lock after kill. Windows file lock is released by OS.
    import msvcrt
    with (DATA/'integration.lock').open('a+b') as lock:
        lock.seek(0,2)
        if lock.tell()==0:lock.write(b'0');lock.flush()
        lock.seek(0)
        try:msvcrt.locking(lock.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise RuntimeError('Another KSM operation is running')
        try:
            if a.mode=='start':
                w=next(w for w in worlds if w['key']==a.world)
                with Api(apiport,w,secret) as api:
                    refresh(api,w)
                    b=workflow_binding(api,w,r,False);require(b['state']=='verified','Run Prepare-KSM.ps1 first')
                    cp=next((x for x in w['checkpoints'] if x['checkpoint']==a.checkpoint),None);require(cp,'Unknown checkpoint')
                    i=w['checkpoints'].index(cp)
                    require(all(all(t['status']=='COMPLETED' for t in x['tasks']) for x in w['checkpoints'][:i]),'Previous checkpoint is not completed')
                    statuses={t['status'] for t in cp['tasks']}
                    require(statuses<= {'PENDING','IN_PROGRESS','COMPLETED'},'Current checkpoint needs human review')
                    # Get the original topic title from the staged native seed scenario.
                    sources=list((a.konnaxion_worlds/'universes'/UNIVERSE/'worlds'/w['key']).rglob('*.json'))
                    titles=[]
                    for source in sources:
                        v=read(source)
                        if isinstance(v,dict) and isinstance(v.get('topics'),list):
                            titles.extend(t['title'] for t in v['topics'] if t.get('key')==cp['topic'])
                    require(len(titles)==1,'Native topic source ambiguous')
                    req={**{k:w[k] for k in ('world_id','release_id','checksum','organization_id')},'world':w['key'],'checkpoint':cp['checkpoint'],'topic_id':cp['topic_id'],'topic_title':titles[0],'scope':scope_for(w,cp),'url':f'http://127.0.0.1:{apiport}/api/v3/ik/interactions','allow_create':statuses=={'PENDING'}}
                    path=DATA/'starts'/w['key']/(cp['checkpoint']+'.json')
                    res=shell('Native-Start.py',{'KSM_NATIVE_REQUEST':canonical(req),'KSM_NATIVE_TOKEN':api.token})
                    write(path,res)
                    require(res['status']=='accepted','Native emission not accepted: '+res['status']+' '+res['error_code']+'; inspect receipt, do not recreate')
                    sid=uuidstr(res['receipt']['data']['signal_id'])
                    require(res['receipt']['data']['workflow_version_id']==b['version_id'],'Unexpected workflow receipt')
                    for _ in range(60):
                        signal=api.request('signals/'+sid)
                        require(signal['organization_id']==w['organization_id'] and signal['payload']['execution_scope']==req['scope'] and signal['payload']['interaction_id']==res['interaction_id'],'Native IK signal scope mismatch')
                        if signal['status']=='PROCESSED':break
                        require(signal['status']!='FAILED','Native signal failed')
                        time.sleep(2)
                    else:raise RuntimeError('Signal still processing; resume same checkpoint, no new decision')
                    refresh(api,w);require(all(t['status'] in ('IN_PROGRESS','COMPLETED') for t in cp['tasks']),'Worker did not start expected review tasks')
                    log('PASS native DecisionRecord -> IK accepted -> Orgo signal processed -> existing tasks started')
                return
            for i,w in enumerate(worlds,1):
                if i>1:time.sleep(7)
                with Api(apiport,w,secret) as api:
                    refresh(api,w);w['workflow']=workflow_binding(api,w,r,a.mode=='prepare')
                log(f'[{i}/13] {w["key"]}: {len(w["checkpoints"])} checkpoints, IK {w["workflow"]["state"]}')
            write(DATA/'bindings.json',{'universe':UNIVERSE,'source':ROOT,'observed_at':now(),'route':r,'worlds':worlds})
            render(worlds,r,webport,a.kx_port)
            if a.mode=='prepare':
                require(all(w['workflow']['state']=='verified' for w in worlds),'IK route not configured; bindings verified, no shared config changed')
            log('PASS 13 Worlds / 70 cases / 153 existing tasks; no other tenants or world releases modified')
        finally:
            lock.seek(0);msvcrt.locking(lock.fileno(),msvcrt.LK_UNLCK,1)
if __name__=='__main__':
    try:main()
    except Exception as e:print('STOP: '+str(e),file=sys.stderr);sys.exit(1)
