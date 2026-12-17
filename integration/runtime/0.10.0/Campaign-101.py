"""KSM 0.10.1: explicitly launched synthetic campaign, no interactive prompts.

Uses only established 0.9 native readers, Orgo revision-checked commands and the
unchanged 0.7 checkpoint starter. Never creates, resets or promotes a World.
"""
from __future__ import annotations
from pathlib import Path
from contextlib import ExitStack,contextmanager
import argparse, collections, hashlib, importlib.util, json, os, re, subprocess, sys, time, unicodedata
HERE=Path(__file__).resolve().parent
LIVE=HERE.parent/'0.9.0'
DATA=HERE/'data'
PLAN=json.loads((HERE/'campaign.json').read_text(encoding='utf-8'))
def need(ok,msg):
    if not ok:raise RuntimeError(msg)
def hashfile(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def load_live():
    expected=json.loads((HERE/'dependencies.json').read_text())
    for name,digest in expected.items():
        need(hashfile(LIVE/name)==digest,'Dépendance 0.9.0 modifiée: '+name)
    spec=importlib.util.spec_from_file_location('ksm090_live',LIVE/'Live.py')
    mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
def norm(s):
    return ' '.join(unicodedata.normalize('NFC',s).split())
def validate_plan(story,plan=PLAN):
    need(plan['classification']=='synthetic_demo_fixture' and plan['universe']=='koali-scenario-mosaic','Plan non synthétique')
    need([w['world'] for w in plan['worlds']]==[w['world_key'] for w in story],'Worlds du plan différents')
    out={};n=0;cpn=0;detours=0
    for w,d in zip(plan['worlds'],story):
        k=w['world'];need([c['checkpoint'] for c in w['checkpoints']]==[c['key'] for c in d['checkpoints']],'Étapes différentes')
        out[k]={}
        for c,dc in zip(w['checkpoints'],d['checkpoints']):
            cpn+=1;cp=c['checkpoint']
            need([t['step'] for t in c['tasks']]==[t['step'] for t in dc['tasks']],'Étapes de tâches différentes')
            out[k][cp]={}
            for t,dt in zip(c['tasks'],dc['tasks']):
                n+=1;need(norm(t['title'])==norm(dt['title']) and 4<=len(t['complete'])<=800,'Titre ou résultat différent')
                if 'detour' in t:
                    detours+=1;need(set(t['detour'])=={'hold','resume'} and all(4<=len(v)<=800 for v in t['detour'].values()),'Détour invalide')
                out[k][cp][t['step']]=t
    need((len(out),cpn,n,detours)==(13,70,153,13),'Plan 13/70/153/13 incorrect')
    return out
def status_history(row,step):
    return [(e['from'],e['to']) for e in row['timeline'] if e['step_ref']==step and e['verified']]
def done_checkpoint(c):
    return c['state']=='verified' and c['case_status']=='resolved'
def decide(w,plan):
    """Pure, deterministic native-state decision. No guessed success."""
    if any(s=='FAILED' for s in w['operations']): return {'kind':'blocked','reason':'Retour natif FAILED'}
    if any(s!='SUCCEEDED' for s in w['operations']):return {'kind':'wait','reason':'Retours asynchrones en cours'}
    cp=next((c for c in w['checkpoints'] if not done_checkpoint(c)),None)
    if cp is None:return {'kind':'done'}
    key=cp['key']; later=w['checkpoints'][w['checkpoints'].index(cp)+1:]
    if any(c['state']!='waiting' for c in later):return {'kind':'blocked','reason':'Des étapes suivantes sont déjà actives', 'checkpoint':key}
    if cp['case_status'] not in ('open','in_progress','resolved'):return {'kind':'blocked','reason':'Dossier terminal inattendu','checkpoint':key}
    if cp['case_status']=='resolved' and cp['state']!='verified':return {'kind':'blocked','reason':'Dossier résolu sans preuve de fin','checkpoint':key}
    if cp['state']=='verified':return {'kind':'resolve','checkpoint':key,'case_id':cp['case_id']}
    if cp['state']=='waiting':
        if any(e['checkpoint']==key for e in w['timeline']):return {'kind':'blocked','reason':'Tâches remises en attente malgré un historique','checkpoint':key}
        return {'kind':'start','checkpoint':key}
    if any(t['status'] in ('FAILED','CANCELLED') for t in cp['tasks']):return {'kind':'blocked','reason':'Tâche terminale en échec/annulée','checkpoint':key}
    if any(t['status']=='PENDING' for t in cp['tasks']):return {'kind':'blocked','reason':'Démarrage partiel; inspecter 0.7.0','checkpoint':key}
    if not all(t['proof'] for t in cp['tasks']):return {'kind':'wait','reason':'Dernier statut non corroboré','checkpoint':key}
    transitions=[]
    for t in cp['tasks']:
        step=t['step'];s=t['status'];p=plan[key][step]
        need(norm(t['title'])==norm(p['title']),'Titre natif différent du plan: '+step)
        h=status_history(w,step)
        if s=='COMPLETED':continue
        d=p.get('detour')
        if d:
            held=('IN_PROGRESS','ON_HOLD') in h
            resumed=('ON_HOLD','IN_PROGRESS') in h
            if s=='ON_HOLD':target='IN_PROGRESS';reason=d['resume']
            elif held and resumed:target='COMPLETED';reason=p['complete']
            # SLA escalation does not renew the reactivity deadline. Never reopen
            # an expired synthetic task just to manufacture a planned hold/resume.
            elif s in ('ESCALATED','IN_PROGRESS') and (s=='ESCALATED' or ('IN_PROGRESS','ESCALATED') in h):
                target='COMPLETED';reason=p['complete']+' [Simulation: détour pause/reprise non exigé après escalade native; historique conservé.]'
            elif s=='IN_PROGRESS':target='ON_HOLD';reason=d['hold']
            else:return {'kind':'blocked','reason':'Transition de détour inconnue: '+step,'checkpoint':key}
        else:
            if s=='ON_HOLD':return {'kind':'blocked','reason':'Pause non prévue: '+step,'checkpoint':key}
            target='COMPLETED';reason=p['complete']
        transitions.append({'id':t['id'],'step':step,'from':s,'to':target,'reason':reason})
    if not transitions:return {'kind':'wait','reason':'Fin native en attente de preuve','checkpoint':key}
    return {'kind':'review','checkpoint':key,'transitions':transitions}

def atomic_json(path,payload):
    path.parent.mkdir(exist_ok=True,parents=True)
    temp=path.with_suffix('.tmp')
    temp.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf8');temp.replace(path)
@contextmanager
def campaign_gate():
    DATA.mkdir(exist_ok=True)
    f=open(DATA/'campaign.lock','a+b')
    try:
        f.seek(0,2)
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:raise RuntimeError('Une campagne KSM 0.10.0 est déjà active')
        try:yield
        finally:
            f.seek(0)
            if os.name=='nt':msvcrt.locking(f.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(f,fcntl.LOCK_UN)
    finally:f.close()

def log(s):
    print(s,flush=True)
def action_key(prefix,ident,payload):
    return 'ksm100-'+prefix+':'+hashlib.sha256(json.dumps([ident,payload],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def exact_snapshot(tasks,cases):
    return ({k:(v['status'],v['revision'],norm(v['title'])) for k,v in tasks.items()},{k:(v['status'],v['revision']) for k,v in cases.items()})
def check_titles(tasks,route,plan):
    for tid,r in route['tasks'].items():
        need(norm(tasks[tid]['title'])==norm(plan[r['checkpoint']][r['step_ref']]['title']),'Titre natif différent du plan: '+r['step_ref'])

def apply_action(live,n,k,api,raw,action):
    """Apply only after pessimistic fresh read, using native optimistic revision."""
    with live.local_gate(timeout=300):
        tasks,cases=live.checked_rows(n,api,k)
        if exact_snapshot(tasks,cases)!=exact_snapshot(raw[0],raw[1]):
            log('  DEFER: état modifié depuis le relevé; nouvelle lecture au tour suivant')
            return False
        kind=action['kind']; cp=action['checkpoint']; org=n.worlds[k][1]['organization_id']
        if kind=='start':
            # The original owner integration script owns the DecisionRecord and IK signal.
            live.pace_login()
            completed=subprocess.run(['pwsh','-NoProfile','-File',str(live.PREV/'Start-Checkpoint.ps1'),'-World',k,'-Checkpoint',cp],env=n.env)
            need(completed.returncode==0,'START natif 0.7 refusé : '+k+'/'+cp+'; vérifier avant reprise')
            log(f'  PASS décision IK et démarrage natif {k}/{cp}')
        elif kind=='resolve':
            cid=action['case_id']; row=cases[cid]
            need(row['status'] in ('open','in_progress'),'État dossier inattendu')
            payload={'status':'resolved','revision':row['revision']}
            out=live.request(api,'cases/'+cid+'/status','PATCH',payload,action_key('resolve',cid,payload))
            need(out['case_id']==cid and out['organization_id']==org and out['status']=='resolved','Réponse de résolution inattendue')
            log(f'  PASS dossier {k}/{cp} résolu')
        elif kind=='review':
            for t in action['transitions']:
                row=tasks[t['id']]
                need(row['status']==t['from'] and t['to'] in live.TRANSITIONS.get(row['status'],set()),'Transition hors contrat')
                payload={'status':t['to'],'revision':row['revision'],'reason':'[SIMULATION KSM 0.10.1 — parcours préétabli] '+t['reason']}
                out=live.request(api,'tasks/'+t['id']+'/status','PATCH',payload,action_key('review',t['id'],payload))
                need(out['task_id']==t['id'] and out['organization_id']==org and out['status']==t['to'],'Réponse de tâche inattendue')
                log(f"  PASS {t['step']}: {t['from']} → {t['to']}")
        else:raise RuntimeError('Action inconnue')
        return True

def capture(live,n,stack,plan):
    raw={}; apis={}
    # Orgo first; Konnaxion second, respecting the qualified 0.8 observation order.
    with live.local_gate(timeout=300):
        for i,k in enumerate(live.KEYS):
            log(f'  Lecture {i+1}/13 · {k}')
            api=stack.enter_context(n.api(k));apis[k]=api
            tasks,cases=live.checked_rows(n,api,k);check_titles(tasks,n.worlds[k][1],plan[k])
            raw[k]=(tasks,cases,api.operations())
        pubs=n.kx_read()
    rows=[live.reconcile(*n.worlds[k],*raw[k],pubs[k]) for k in live.KEYS]
    return apis,raw,pubs,rows

def verify_task_history(tid,route,detail,pubs):
    """Match all native status changes, not merely a latest status or synthetic journal."""
    need(detail['task_id']==tid and detail['organization_id']==route['organization_id'] and detail['status']=='COMPLETED','Tâche non terminale ou étrangère')
    evs=[e for e in detail['timeline'] if e['event_type']=='TaskStatusChanged']
    by={p['summary']['event_id']:p for p in pubs if p['subject_id']==tid}
    need(len(by)==sum(p['subject_id']==tid for p in pubs),'Publication dupliquée')
    need(set(by)=={e['id'] for e in evs} and len(evs)==len(by),'Événements Orgo / Konnaxion différents')
    evs.sort(key=lambda e:(e['created_at'],e['id']))
    prev='PENDING'; transitions=[]
    for e in evs:
        s=by[e['id']]['summary'];p=e['payload']
        need(e['organization_id']==route['organization_id'] and e['aggregate_id']==tid and e['aggregate_type']=='task' and p['from']==s['from']==prev and p['to']==s['to'] and p['to']!=prev,'Chaîne de statuts incohérente')
        transitions.append((p['from'],p['to']));prev=p['to']
    need(bool(evs) and transitions[0]==('PENDING','IN_PROGRESS') and prev=='COMPLETED','Chronologie native incomplète')
    return transitions
def read_task_history(live,api,tid,org):
    # The task-detail endpoint caps its timeline at 100. Use the native paginated
    # evidence endpoint instead, checking the complete stable count and scope.
    out=[]; seen=set(); total=None
    for _ in range(100):
        page=live.request(api,f'work/task/{tid}/timeline?limit=100&offset={len(out)}')
        items=page['items']; count=page['total']
        need(type(count) is int and 0<=count<=10000 and isinstance(items,list),'Pagination native invalide')
        if total is None:total=count
        need(count==total and len(items)==min(100,total-len(out)),'Historique natif modifié ou incomplet')
        for e in items:
            need(e['organization_id']==org and e['aggregate_type']=='task' and e['aggregate_id']==tid and e['id'] not in seen,'Événement natif hors périmètre ou dupliqué')
            seen.add(e['id']);out.append(e)
        if len(out)==total:return out
    raise RuntimeError('Limite de pagination historique atteinte')

def audit(live,n,apis,raw,pubs,rows,plan):
    report={'classification':'synthetic_demo_fixture','campaign_version':'0.10.1','universe':live.UNIVERSE,'captured_at':live.now(),'all_task_events_verified':False,'worlds':[]}
    with live.local_gate(timeout=300):
        # Recheck CURRENT scope before the final native task histories.
        native=n.kx_read()
        for w in rows:
            k=w['key'];api=apis[k];route=n.worlds[k][1];data=raw[k]
            need(all(done_checkpoint(c) for c in w['checkpoints']) and set(w['operations'])=={'SUCCEEDED'},'World incomplet: '+k)
            current=live.checked_rows(n,api,k)
            need(exact_snapshot(*current)==exact_snapshot(data[0],data[1]),'État modifié pendant audit')
            need(pubs[k]==native[k],'Publications modifiées pendant audit; relancer sans reset')
            need(w['verified_events']==len(pubs[k])==w['operations']['SUCCEEDED'],'Opérations et preuves incomplètes')
            log('AUDIT '+k)
            cp_report=[]
            for c in w['checkpoints']:
                task_report=[]
                for t in c['tasks']:
                    tid=t['id']; detail={**current[0][tid],'timeline':read_task_history(live,api,tid,route['organization_id'])}
                    hist=verify_task_history(tid,route,detail,pubs[k])
                    expected_detour='detour' in plan[k][c['key']][t['step']]
                    actual_detour=('IN_PROGRESS','ON_HOLD') in hist and ('ON_HOLD','IN_PROGRESS') in hist
                    task_report.append({'step':t['step'],'status':'COMPLETED','event_count':len(hist),'transitions':[list(x) for x in hist],'planned_detour':expected_detour,'detour_observed':actual_detour,'detour_not_observed_with_escalation':expected_detour and not actual_detour and ('IN_PROGRESS','ESCALATED') in hist})
                cp_report.append({'checkpoint':c['key'],'case_status':'resolved','tasks':task_report})
            report['worlds'].append({'world':k,'title':w['title'],'publication_count':len(pubs[k]),'checkpoints':cp_report})
    tasks=[t for w in report['worlds'] for c in w['checkpoints'] for t in c['tasks']]
    report['totals']={'worlds':len(report['worlds']),'checkpoints':sum(len(w['checkpoints']) for w in report['worlds']),'tasks':len(tasks),'verified_native_events':sum(t['event_count'] for t in tasks),'detours_expected':sum(t['planned_detour'] for t in tasks),'detours_observed':sum(t['planned_detour'] and t['detour_observed'] for t in tasks),'detours_not_observed_with_escalation':sum(t['detour_not_observed_with_escalation'] for t in tasks)}
    need((report['totals']['worlds'],report['totals']['checkpoints'],report['totals']['tasks'])==(13,70,153),'Audit périmètre différent')
    report['all_task_events_verified']=True
    report['all_planned_detours_observed']=report['totals']['detours_observed']==13
    atomic_json(DATA/'campaign-report.json',report)
    log('PASS 13 Worlds / 70 dossiers résolus / 153 tâches terminées / '+str(report['totals']['verified_native_events'])+' événements natifs exacts')
    log('Détours prévus observés: '+str(report['totals']['detours_observed'])+'/13')
    log('Détours non observés avec escalade native: '+str(report['totals']['detours_not_observed_with_escalation']))
    log('Rapport: '+str(DATA/'campaign-report.json'))
    if not report['all_planned_detours_observed']:
        log('ATTENTION: certains détours historiques n’ont pas été observés; aucun événement n’est inventé pour les remplacer.')
    return report

def run(live,n,plan,max_rounds):
    idle=0
    for round_no in range(1,max_rounds+1):
        log(f'\n=== CAMPAGNE SYNTHÉTIQUE — tour {round_no}/{max_rounds} ===')
        with ExitStack() as stack:
            apis,raw,pubs,rows=capture(live,n,stack,plan)
            totals=live.summarize(rows);resolved=sum(done_checkpoint(c) for w in rows for c in w['checkpoints'])
            log(f"{resolved}/70 dossiers résolus · {totals['task_status'].get('COMPLETED',0)}/153 tâches · {totals['verified_events']} retours corroborés")
            actions={w['key']:decide(w,plan[w['key']]) for w in rows}
            atomic_json(DATA/'progress.json',{'classification':'synthetic_demo_fixture','at':live.now(),'round':round_no,'totals':totals,'resolved':resolved,'actions':{k:{f:v for f,v in a.items() if f!='transitions'} for k,a in actions.items()}})
            for k,a in actions.items():log(f"  {k}: {a['kind']} {a.get('checkpoint','')} {a.get('reason','')}")
            blocked=[(k,a) for k,a in actions.items() if a['kind']=='blocked']
            need(not blocked,'Blocage natif: '+str(blocked[0]) if blocked else '')
            if all(a['kind']=='done' for a in actions.values()):
                return audit(live,n,apis,raw,pubs,rows,plan)
            changed=False
            for k,a in actions.items():
                if a['kind'] in ('start','review','resolve'):
                    log(f"\n[{k}/{a['checkpoint']}] {a['kind']}")
                    changed=apply_action(live,n,k,apis[k],raw[k],a) or changed
        idle=0 if changed else idle+1
        need(idle<5,'Aucune progression après cinq relevés; inspecter les retours. Reprise sans reset.')
        if not changed:time.sleep(15)
    raise RuntimeError('Limite de tours atteinte. Relancer pour reprendre depuis les états natifs, sans reset.')

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--apply',action='store_true',help='Autorise exactement le plan de simulation local')
    p.add_argument('--max-rounds',type=int,default=50)
    args=p.parse_args()
    live=load_live(); plan=validate_plan(live.STORY)
    need(1<=args.max_rounds<=100,'Budget de tours invalide')
    if not args.apply:log('PLAN: 13 Worlds / 70 checkpoints / 153 tâches / 13 détours. --apply lance le parcours synthétique. Aucun appel runtime.');return
    secret=os.environ.pop('KSM_PASSWORD','');need(len(secret)>=12,'Credential DPAPI absente')
    DATA.mkdir(exist_ok=True)
    with campaign_gate():
        n=live.Native(secret)
        log('RUN KSM 0.10.1 / 13 Worlds — reprise sans boucle de réouverture ni reset.')
        run(live,n,plan,args.max_rounds)
if __name__=='__main__':
    try:main()
    except KeyboardInterrupt:log('STOP demandé. Les états natifs déjà persistés sont conservés. Relancer pour reprendre.');sys.exit(130)
    except Exception as e:print('STOP: '+str(e)[:400],file=sys.stderr,flush=True);sys.exit(1)
