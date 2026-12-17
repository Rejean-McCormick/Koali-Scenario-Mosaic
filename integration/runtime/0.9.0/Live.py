"""KSM local review console. Owner systems retain all authority.
Read-only unless the explicit review command is invoked. No browser mutation API.
"""
from __future__ import annotations
import argparse, collections, datetime as dt, hashlib, http.client, importlib.util, json, os, re, subprocess, sys, threading, time, uuid
from pathlib import Path
from contextlib import contextmanager
from urllib.parse import urlsplit
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'0.7.0'; RETURN=HERE.parent/'0.8.0'; OLD=HERE.parent/'0.6.0'
UNIVERSE='koali-scenario-mosaic'
STORY=json.loads((HERE/'storyboard.json').read_text(encoding='utf8'))
KEYS=[w['world_key'] for w in STORY]
STATUS={'PENDING','IN_PROGRESS','ON_HOLD','COMPLETED','FAILED','ESCALATED','CANCELLED'}
TRANSITIONS={'IN_PROGRESS':{'COMPLETED','ON_HOLD','FAILED'},'ESCALATED':{'IN_PROGRESS','COMPLETED','FAILED'},'ON_HOLD':{'IN_PROGRESS','CANCELLED'}}
PORT=4329
DATA=HERE/'data'
def need(ok,msg):
    if not ok: raise RuntimeError(msg)
def read(p): return json.loads(Path(p).read_text(encoding='utf-8-sig'))
def now(): return dt.datetime.now(dt.timezone.utc).isoformat()
def uuid_ok(x):
    try:return str(uuid.UUID(x))==x
    except (ValueError,TypeError,AttributeError):return False
@contextmanager
def local_gate(timeout=180):
    DATA.mkdir(exist_ok=True)
    # OS file lock is released by the kernel on interruption. No stale-lock deletion.
    f=open(DATA/'native-access.lock','a+b')
    try:
        f.seek(0,2)
        if f.tell()==0:f.write(b'0');f.flush()
        deadline=time.monotonic()+timeout
        while True:
            try:
                f.seek(0)
                if os.name=='nt':
                    import msvcrt
                    msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
                else:
                    import fcntl
                    fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
                break
            except OSError:
                if time.monotonic()>=deadline:raise RuntimeError('Autre lecture/revue KSM 0.9 active; attendre ou fermer sa console')
                time.sleep(1)
        try:yield
        finally:
            f.seek(0)
            if os.name=='nt':msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f,fcntl.LOCK_UN)
    finally:f.close()

def pace_login():
    # Native login throttle is 10 per minute; share pacing across 0.9 processes.
    path=DATA/'last-login.txt'
    try:elapsed=time.time()-float(path.read_text())
    except (OSError,ValueError):elapsed=100
    if 0<=elapsed<7.2:time.sleep(7.2-elapsed)
    path.write_text(str(time.time()))

def load_old():
    p=RETURN/'Check-Return.py'
    need(p.is_file() and (PREV/'Start-Checkpoint.ps1').is_file() and (PREV/'data/bindings.json').is_file(),'Installation 0.7/0.8 manquante')
    spec=importlib.util.spec_from_file_location('ksm_return_native',p)
    m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m

def validate_registry(reg,b):
    need(reg['universe']==b['universe']==UNIVERSE,'Univers différent')
    need([x['key'] for x in b['worlds']]==KEYS and len(reg['routes'])==13,'Liste de Worlds différente')
    routes={r['world_key']:r for r in reg['routes']}
    need(set(routes)==set(KEYS),'Registry incomplet')
    orgs=set(); cases=set(); tids=set(); result={}
    for design,w in zip(STORY,b['worlds']):
        k=w['key'];r=routes[k]; org=w['organization_id']
        need(org==r['organization_id'] and uuid_ok(org) and org not in orgs and w['slug']==r['slug']==k+'-050','Organisation différente')
        orgs.add(org)
        need(all(str(w[f])==str(r[f]) for f in ('world_id','release_id','release','checksum')) and w['workflow']['state']=='verified','Release différente')
        need([c['checkpoint'] for c in w['checkpoints']]==[c['key'] for c in design['checkpoints']],'Checkpoints différents')
        mapped={}
        for c,dc in zip(w['checkpoints'],design['checkpoints']):
            need(uuid_ok(c['case_id']) and c['case_id'] not in cases,'Dossier dupliqué');cases.add(c['case_id'])
            need({t['step'] for t in c['tasks']}=={t['step'] for t in dc['tasks']},'Références de tâches différentes')
            for t in c['tasks']:
                tid=t['id'];need(uuid_ok(tid) and tid not in tids,'Tâche dupliquée');tids.add(tid)
                mapped[tid]={'case_id':c['case_id'],'topic_id':str(c['topic_id']),'checkpoint':c['checkpoint'],'step_ref':t['step']}
        need(mapped==r['tasks'],'Binding non conforme à 0.8.0')
        result[k]=(w,r,design)
    need((len(orgs),len(cases),len(tids))==(13,70,153),'Périmètre différent')
    return result

class Native:
    def __init__(self,secret):
        self.mod=load_old();self.secret=secret
        self.env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8'}
        self.env.pop('KSM_PASSWORD',None)
        self.kx=Path(r'C:\mycode\Konnaxion\Konnaxion\backend')
        self.orgo=Path(r'C:\mycode\Orgo\Orgo')
        self.port=read(OLD/'data/journal.json')['fingerprint']['apiport']
        need(self.mod.run(['docker','compose','port','api','4000'],self.orgo,self.env).strip()==f'127.0.0.1:{self.port}','Orgo API différente')
        reg=read(Path(os.environ['LOCALAPPDATA'])/'Koali/KSM/ik-080/routes.json')
        self.worlds=validate_registry(reg,read(PREV/'data/bindings.json'))
        need(read(RETURN/'data/return-report.json')['t0_all_verified'] is True,'Qualification initiale 0.8 manquante')
    def api(self,k):
        pace_login()
        return self.mod.ReturnApi(self.port,self.worlds[k][0],self.secret)
    def kx_read(self):
        preflight="""from django.db import connection,transaction
from konnaxion.ethikos.ksm_impact import load_routes,UNIVERSE
from konnaxion.worlds.models import WorldRelease
with transaction.atomic():
    with connection.cursor() as cur: cur.execute('SET TRANSACTION READ ONLY')
    for route in load_routes()['routes']:
        rel=WorldRelease.objects.select_related('world__universe').get(pk=route['release_id'],world_id=route['world_id'])
        w=rel.world
        if not (w.universe.key==UNIVERSE and w.key==route['world_key'] and w.universe.visibility=='private' and w.visibility=='private' and w.status=='active' and w.current_release_id==rel.pk and rel.status=='current' and rel.seed_version=='0.5.0' and rel.seed_checksum==route['checksum']): raise RuntimeError('Private CURRENT World scope changed')
"""
        cmd=preflight+f'exec(compile(open({str(RETURN/"Kx-Readback.py")!r},encoding="utf-8").read(),"Kx-Readback.py","exec"))' 
        result=self.mod.marker(self.mod.run([self.kx/'.venv/Scripts/python.exe',self.kx/'manage.py','shell','--settings=config.settings.local','-c',cmd],self.kx,self.env))
        need(set(result)==set(KEYS),'Preuves Konnaxion incomplètes')
        return result

def request(api,path,method='GET',body=None,key=None):
    # No arbitrary hosts, redirects, global tokens or paths supplied from browser.
    headers={'Authorization':'Bearer '+api.token,'X-Orgo-World-Key':api.world['key'],'Accept':'application/json'}
    if body is not None:headers['Content-Type']='application/json'
    if key:headers['Idempotency-Key']=key
    c=http.client.HTTPConnection('127.0.0.1',api.port,timeout=45)
    try:
        c.request(method,'/api/v3/'+path,body=json.dumps(body,ensure_ascii=True) if body is not None else None,headers=headers)
        res=c.getresponse(); status=res.status
        payload=json.loads(res.read(8_000_001))
        need(status in (200,201) and payload.get('ok') is True,f'API Orgo HTTP {status} — {method} {path.split("?")[0]}')
        return payload['data']
    finally:c.close()

def checked_rows(n,api,k):
    w,r,d=n.worlds[k]; org=r['organization_id']
    actor=request(api,'auth/me')
    need(actor['organizationId']==org,'Session Orgo hors périmètre')
    def page(kind,idkey,expected):
        payload=request(api,kind+'?limit=100&offset=0')
        items=payload['items']; by={v[idkey]:v for v in items}
        need(len(by)==len(items)==payload['total'] and set(by)==set(expected),'Population '+kind+' modifiée: '+k)
        for v in items:
            m=v['metadata']
            need(v['organization_id']==org and m['synthetic'] is True and m['review_only'] is True and m['world_key']==k and m['universe_key']==UNIVERSE,'Metadata non synthétique')
        return by
    tasks=page('tasks','task_id',r['tasks'])
    cases=page('cases','case_id',[c['case_id'] for c in w['checkpoints']])
    for c in w['checkpoints']:
        m=cases[c['case_id']]['metadata'];cp=c['checkpoint']
        need(m['checkpoint']==cp and m['scenario_topic_ref']==k+'-'+cp.lower(),'Dossier non conforme')
        for t in c['tasks']:
            row=tasks[t['id']];m=row['metadata']
            need(row['case_id']==c['case_id'] and row['status'] in STATUS and type(row['revision']) is int and m['checkpoint']==cp and m['scenario_topic_ref']==k+'-'+cp.lower() and m['step_ref']==t['step'],'Tâche non conforme')
    return tasks,cases

def reconcile(w,r,design,tasks,cases,ops,pubs):
    k=w['key']; routes=r['tasks']; org=r['organization_id']
    actual={p['external_reference']:p for p in pubs}
    need(len(actual)==len(pubs),'Publication dupliquée')
    verified=set(); counts=collections.Counter(); seen=set()
    for op in ops:
        if op['provider']!='konnaxion' or op['operation']!='ksm_publish_task_status_v1':continue
        ref=op['request_metadata']['external_reference']; tid=op['subject_id']
        need(isinstance(ref,str) and ref.startswith('ksm:task-event:') and uuid_ok(ref[15:]) and op['idempotency_key']=='ksm-event:'+ref[15:] and op.get('external_reference') in (None,ref),'Référence opération native différente')
        need(op['organization_id']==org and tid in routes and ref not in seen,'Opération hors périmètre / dupliquée');seen.add(ref)
        counts[op['status']]+=1
        if op['status']=='SUCCEEDED':
            p=actual.get(ref)
            need(p and p['operation_id']==op['id'] and p['subject_id']==tid and str(p['id'])==str(op['receipt']['data']['impact_publication_id']),'Reçu natif différent')
            verified.add(ref)
    timeline=[]; event_by_task=collections.defaultdict(list)
    for p in pubs:
        s=p['summary']; tid=s['task_id'];rref=routes.get(tid)
        need(rref and p['subject_id']==tid and s['world_key']==k and str(s['release_id'])==str(r['release_id']) and str(s['topic_id'])==rref['topic_id'] and s['case_id']==rref['case_id'] and p['checkpoint']==rref['checkpoint'] and s['step_ref']==rref['step_ref'] and s['kind']=='TaskStatusChanged' and uuid_ok(s['event_id']) and s['from'] in STATUS and s['to'] in STATUS and p['external_reference']=='ksm:task-event:'+s['event_id'],'Publication hors périmètre')
        item={f:s[f] for f in ('step_ref','from','to','occurred_at')}
        item.update(checkpoint=p['checkpoint'],verified=p['external_reference'] in verified,published_at=p['published_at'])
        timeline.append(item);event_by_task[tid].append(item)
    cps=[]
    for c,dc in zip(w['checkpoints'],design['checkpoints']):
        ts=[]
        for t in c['tasks']:
            tid=t['id']; row=tasks[tid]
            hist=sorted(event_by_task[tid],key=lambda x:x['occurred_at'])
            proven=bool(hist) and hist[-1]['to']==row['status'] and hist[-1]['verified']
            # All known task events must have matched receipts, including start.
            all_proven=proven and all(e['verified'] for e in hist) and any(e['from']=='PENDING' and e['to']=='IN_PROGRESS' for e in hist)
            ts.append({'step':t['step'],'id':tid,'title':row['title'],'status':row['status'],'proof':all_proven})
        if all(t['status']=='COMPLETED' and t['proof'] for t in ts):state='verified'
        elif any(t['status'] in ('ESCALATED','FAILED','CANCELLED','ON_HOLD') for t in ts):state='attention'
        elif all(t['status']=='PENDING' for t in ts):state='waiting'
        else:state='active'
        cps.append({'key':c['checkpoint'],'title':dc['title'],'description':dc['description'],'case_id':c['case_id'],'case_status':cases[c['case_id']]['status'],'topic_id':c['topic_id'],'tasks':ts,'state':state})
    # Native statuses and receipts are snapshots, not proofs of real outcomes.
    return {'key':k,'title':design['fr']['title'],'english':design['en']['title'],'story':design['fr']['story'],'story_en':design['en']['story'],'systems':design['systems'],'slug':w['slug'],'release':r['release'],'checkpoints':cps,'operations':dict(counts),'publications':len(pubs),'verified_events':len(verified),'timeline':sorted(timeline,key=lambda x:x['occurred_at'])}

def observe(n,keys,progress=lambda s:None,delay=7):
    raw={}
    for i,k in enumerate(keys):
        if i:time.sleep(delay)
        progress(f'{i+1}/{len(keys)} · {k}')
        with n.api(k) as api:
            tasks,cases=checked_rows(n,api,k)
            ops=api.operations()
        raw[k]=(tasks,cases,ops)
    progress('Lecture native Konnaxion')
    pubs=n.kx_read()
    return [reconcile(*n.worlds[k],*raw[k],pubs[k]) for k in keys]

def summarize(rows):
    cps=[c for w in rows for c in w['checkpoints']]; ts=[t for c in cps for t in c['tasks']]
    return {'worlds':len(rows),'checkpoints':len(cps),'verified_checkpoints':sum(c['state']=='verified' for c in cps),'tasks':len(ts),'task_status':dict(collections.Counter(t['status'] for t in ts)),'publications':sum(w['publications'] for w in rows),'verified_events':sum(w['verified_events'] for w in rows),'operations':dict(sum((collections.Counter(w['operations']) for w in rows),collections.Counter()))}

def review(n,k,cp):
    """Interactive explicit synthetic review, only native commands with optimistic revisions."""
    need(k in KEYS and cp in [c['key'] for c in n.worlds[k][2]['checkpoints']],'World/checkpoint inconnu')
    w,r,d=n.worlds[k]
    c=next(x for x in w['checkpoints'] if x['checkpoint']==cp)
    observed=observe(n,[k],delay=0)[0]
    need(all(st=='SUCCEEDED' for st in observed['operations']),'Attendre les retours ou résoudre les erreurs avant la revue')
    need(all(x['state']=='verified' and x['case_status']=='resolved' for x in observed['checkpoints'][:int(cp[1:])]),'Étapes précédentes non vérifiées')
    print('\nREVUE SYNTHÉTIQUE — '+d['fr']['title']+' / '+cp)
    print(next(x['description'] for x in d['checkpoints'] if x['key']==cp))
    print('Aucun résultat réel, aucun vote ni attestation institutionnelle. Pas de données personnelles.')
    with n.api(k) as api:
        tasks,cases=checked_rows(n,api,k)
        plan=[]
        for t in c['tasks']:
            row=tasks[t['id']]; old=row['status'];step=t['step'];rev=row['revision']
            allowed=sorted(TRANSITIONS.get(old,set()))
            if not any(e['step_ref']==step and e['from']=='PENDING' and e['to']=='IN_PROGRESS' and e['verified'] for e in observed['timeline']):
                allowed=[]
            print('\n'+row['title']+' — '+old)
            if not allowed:
                print('Aucune transition de revue disponible (démarrage non prouvé ou terminal).');continue
            print('0. Ne rien changer')
            for i,st in enumerate(allowed,1):print(f'{i}. {st}')
            choice=input('Choix [0]: ').strip()
            if not choice or choice=='0':continue
            need(choice.isdigit() and 1<=int(choice)<=len(allowed),'Choix invalide')
            target=allowed[int(choice)-1]
            reason=input('Justification de simulation (sans données personnelles): ').strip()
            need(4<=len(reason)<=800,'Justification de 4 à 800 caractères requise')
            plan.append((t,old,rev,{'status':target,'revision':rev,'reason':'[SIMULATION KSM — revue opérateur] '+reason}))
        if not plan:print('NOOP: aucune modification');return
        print(f'\n{len(plan)} transitions ciblées dans {k}/{cp}. Elles seront persistées dans Orgo.')
        if input('Taper SIMULATION pour appliquer: ').strip()!='SIMULATION':print('Annulé');return
        # Recheck native release registry after the operator's review, then authenticate again.
    n.kx_read()
    with n.api(k) as api:
        fresh,_=checked_rows(n,api,k)
        need(all(fresh[t['id']]['revision']==rev and fresh[t['id']]['status']==old for t,old,rev,payload in plan),'Révision modifiée, relancer la revue')
        for t,old,rev,payload in plan:
            key='ksm090-review:'+hashlib.sha256(json.dumps([t['id'],payload],sort_keys=True).encode()).hexdigest()
            out=request(api,'tasks/'+t['id']+'/status','PATCH',payload,key)
            need(out['task_id']==t['id'] and out['organization_id']==r['organization_id'] and out['status']==payload['status'],'Réponse native inattendue; inspecter sans rejouer')
            print('PASS commande native de revue synthétique: '+t['step']+' '+old+' → '+payload['status'],flush=True)
    print('Retour asynchrone: attendre la prochaine lecture. Aucun rejeu automatique.')

def resolve_case(n,k,cp):
    w,r,d=n.worlds[k]
    observed=observe(n,[k],delay=0)[0]
    need(all(st=='SUCCEEDED' for st in observed['operations']),'Attendre les retours ou résoudre les erreurs avant de résoudre le dossier')
    match=next((c for c in observed['checkpoints'] if c['key']==cp),None)
    need(match and match['state']=='verified','Toutes les tâches et leurs preuves doivent être complètes')
    if match['case_status']=='resolved':print('NOOP dossier déjà résolu');return
    need(match['case_status'] in ('open','in_progress'),'Dossier non résoluble')
    if input('Taper SIMULATION pour résoudre ce dossier synthétique: ').strip()!='SIMULATION':return
    n.kx_read()
    with n.api(k) as api:
        tasks,cases=checked_rows(n,api,k)
        cid=match['case_id'];row=cases[cid]
        need(all(tasks[t['id']]['status']=='COMPLETED' for t in match['tasks']),'État modifié')
        if row['status']=='resolved':return
        need(row['status'] in ('open','in_progress'),'État dossier modifié')
        payload={'status':'resolved','revision':row['revision']}
        key='ksm090-resolve:'+hashlib.sha256(json.dumps([cid,payload],sort_keys=True).encode()).hexdigest()
        out=request(api,'cases/'+cid+'/status','PATCH',payload,key)
        need(out['case_id']==cid and out['organization_id']==r['organization_id'] and out['status']=='resolved','Réponse native inattendue')
        print('PASS dossier synthétique résolu. Retour de tâche distinct du statut du dossier.')

def next_checkpoint(n,k):
    need(k in KEYS,'World inconnu')
    row=observe(n,[k],delay=0)[0]
    need(all(st=='SUCCEEDED' for st in row['operations']),'Retours non terminaux/échoués')
    for c in row['checkpoints']:
        if c['state']=='verified':
            need(c['case_status']=='resolved','Résoudre le dossier synthétique précédent avec Resolve-Checkpoint.ps1')
            continue
        need(c['state']=='waiting','Étape actuelle à examiner dans Orgo avant la suivante')
        # Existing 0.7 script owns all starts and its own gate / lock.
        print('START '+k+' '+c['key'],flush=True)
        return c['key']
    print('Toutes les étapes sont vérifiées',file=sys.stderr);return None

def serve(native):
    lock=threading.Lock(); state={'phase':'loading','progress':'Initialisation','captured_at':None,'worlds':[],'totals':{}}
    def cycle():
        nonlocal state
        while True:
            with lock:state={**state,'phase':'loading','progress':'Lecture des systèmes'}
            def progress(s):
                with lock:state['progress']=s
            try:
                with local_gate():
                    rows=observe(native,KEYS,progress)
                with lock:state={'phase':'ready','progress':'','captured_at':now(),'worlds':rows,'totals':summarize(rows)}
                print('PASS observation native 13/70/153',flush=True)
            except Exception as e:
                # Never export raw native payloads or credentials. Old states explicitly stale.
                with lock:state={**state,'phase':'error','progress':'Lecture interrompue — vérifier la console et les services.'}
                print('STOP observation: '+str(e)[:300],file=sys.stderr,flush=True)
            time.sleep(180)
    assets={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.headers.get('Host')!=f'127.0.0.1:{PORT}' or self.headers.get('Sec-Fetch-Site')=='cross-site' and self.path=='/state':
                self.send_error(403);return
            if self.path=='/state':
                with lock:b=json.dumps(state,ensure_ascii=False).encode()
                typ='application/json; charset=utf-8'
            elif self.path in assets:
                name,typ=assets[self.path];b=(HERE/'web'/name).read_bytes()
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',typ);self.send_header('Content-Length',str(len(b)))
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self'; script-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
            self.end_headers();self.wfile.write(b)
        def log_message(self,*args):pass
        def do_POST(self):self.send_error(405)
        do_PATCH=do_POST;do_PUT=do_POST;do_DELETE=do_POST
    server=ThreadingHTTPServer(('127.0.0.1',PORT),Handler)
    threading.Thread(target=cycle,daemon=True).start()
    print(f'KSM LIVE http://127.0.0.1:{PORT}/ — Ctrl+C pour fermer',flush=True)
    import webbrowser
    webbrowser.open(f'http://127.0.0.1:{PORT}/')
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()

def main():
    p=argparse.ArgumentParser();sub=p.add_subparsers(dest='cmd',required=True)
    sub.add_parser('serve');sub.add_parser('check')
    r=sub.add_parser('review');r.add_argument('--world',choices=KEYS,required=True);r.add_argument('--checkpoint',required=True);
    rc=sub.add_parser('resolve');rc.add_argument('--world',choices=KEYS,required=True);rc.add_argument('--checkpoint',required=True)
    a=sub.add_parser('next');a.add_argument('--world',choices=KEYS,required=True)
    arg=p.parse_args()
    secret=os.environ.pop('KSM_PASSWORD','');need(len(secret)>=12,'Credential DPAPI absent')
    n=Native(secret)
    if arg.cmd=='serve':serve(n)
    else:
        print('Attente du verrou local si un relevé est en cours…',flush=True)
        with local_gate():
            if arg.cmd=='review':review(n,arg.world,arg.checkpoint)
            elif arg.cmd=='resolve':resolve_case(n,arg.world,arg.checkpoint)
            elif arg.cmd=='next':
                cp=next_checkpoint(n,arg.world)
                if cp:
                    pace_login()
                    completed=subprocess.run(['pwsh','-NoProfile','-File',str(PREV/'Start-Checkpoint.ps1'),'-World',arg.world,'-Checkpoint',cp],env=n.env)
                    need(completed.returncode==0,'Démarrage natif 0.7 refusé; aucun contournement')
            else:
                rows=observe(n,KEYS,lambda s:print(s,flush=True));print(json.dumps(summarize(rows),ensure_ascii=False,indent=2))
if __name__=='__main__':
    try:main()
    except Exception as e:print('STOP: '+str(e)[:300],file=sys.stderr);sys.exit(1)
