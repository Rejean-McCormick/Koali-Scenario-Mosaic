"""Offline native-contract simulation only; fixture events never written to an owner."""
import copy,importlib.util,json,pathlib,sys,uuid
P=pathlib.Path(__file__).resolve().parent
def load(name,p):
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
C=load('campaign100',P/'Campaign.py')
L=load('live090_test',C.LIVE/'Live.py')
F=load('fixture090',C.LIVE/'Test-Live.py')
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'offline-campaign:'+str(s)))
def fail(fn):
    try:fn()
    except (RuntimeError,KeyError,ValueError,TypeError):return
    raise AssertionError('Expected rejection')
def main():
    plan=C.validate_plan(L.STORY);reg,b,raw=F.fixture();worlds=L.validate_registry(reg,b)
    for k in L.KEYS:
        tasks,cases,ops,pubs=raw[k]
        for v in tasks.values():v['revision']=0
        for v in cases.values():v['revision']=0
    counter=0
    def event(k,tid,new):
        nonlocal counter
        w,r,d=worlds[k];tasks,cases,ops,pubs=raw[k];row=tasks[tid];old=row['status'];ref=r['tasks'][tid]
        assert new in ({'IN_PROGRESS'} if old=='PENDING' else L.TRANSITIONS[old])
        counter+=1;eid=uid('event'+str(counter));oid=uid('op'+str(counter));ext='ksm:task-event:'+eid
        stamp=f'2026-02-01T00:{counter//60:02d}:{counter%60:02d}Z';idx=len(pubs)+1
        summary={'kind':'TaskStatusChanged','event_id':eid,'world_key':k,'task_id':tid,'case_id':ref['case_id'],'topic_id':ref['topic_id'],'step_ref':ref['step_ref'],'release_id':str(r['release_id']),'from':old,'to':new,'occurred_at':stamp}
        pubs.append({'id':idx,'subject_id':tid,'external_reference':ext,'operation_id':oid,'summary':summary,'checkpoint':ref['checkpoint'],'published_at':stamp})
        ops.append({'id':oid,'organization_id':r['organization_id'],'provider':'konnaxion','operation':'ksm_publish_task_status_v1','external_reference':ext,'subject_id':tid,'status':'SUCCEEDED','request_metadata':{'external_reference':ext},'idempotency_key':'ksm-event:'+eid,'receipt':{'data':{'impact_publication_id':idx}}})
        row['status']=new;row['revision']+=1
    # Match the user's confirmed T0->T1 roadworks state.
    road='ksm-roadworks';w,r,d=worlds[road]
    for t in w['checkpoints'][0]['tasks']:event(road,t['id'],'COMPLETED')
    raw[road][1][w['checkpoints'][0]['case_id']]['status']='resolved'
    for t in w['checkpoints'][1]['tasks']:event(road,t['id'],'IN_PROGRESS')
    def read(k):return L.reconcile(*worlds[k],*raw[k])
    # No action if pending or proof incomplete; terminal failure and foreign sequence stop.
    sample=read(road);other=copy.deepcopy(sample);other['operations']['RUNNING']=1;assert C.decide(other,plan[road])['kind']=='wait'
    other=copy.deepcopy(sample);other['operations']['FAILED']=1;assert C.decide(other,plan[road])['kind']=='blocked'
    other=copy.deepcopy(sample);other['checkpoints'][1]['tasks'][0]['proof']=False;assert C.decide(other,plan[road])['kind']=='wait'
    other=copy.deepcopy(sample);other['checkpoints'][2]['state']='active';assert C.decide(other,plan[road])['kind']=='blocked'
    other=copy.deepcopy(sample);other['checkpoints'][1]['tasks'][0]['status']='ON_HOLD';assert C.decide(other,plan[road])['kind']=='blocked'
    bad=copy.deepcopy(C.PLAN);bad['worlds'][0]['checkpoints'][0]['tasks'][0]['step']='foreign';fail(lambda:C.validate_plan(L.STORY,bad))
    for bucket in range(1,51):
        moves=0
        for k in L.KEYS:
            row=read(k);a=C.decide(row,plan[k]);tasks,cases,ops,pubs=raw[k]
            if a['kind']=='done':continue
            assert a['kind'] in ('start','review','resolve'),(k,a)
            cp=next(x for x in row['checkpoints'] if x['key']==a['checkpoint'])
            assert all(C.done_checkpoint(x) for x in row['checkpoints'][:row['checkpoints'].index(cp)])
            if a['kind']=='start':
                for t in cp['tasks']:event(k,t['id'],'IN_PROGRESS')
            elif a['kind']=='review':
                for t in a['transitions']:assert tasks[t['id']]['status']==t['from'];event(k,t['id'],t['to'])
            else:
                assert cp['state']=='verified';cases[a['case_id']]['status']='resolved';cases[a['case_id']]['revision']+=1
            moves+=1
        if not moves:break
    else:raise AssertionError('Failed to terminate')
    rows=[read(k) for k in L.KEYS]
    total=L.summarize(rows)
    assert total['task_status']=={'COMPLETED':153} and total['verified_checkpoints']==70
    assert all(C.decide(w,plan[w['key']])['kind']=='done' for w in rows)
    detours=0;event_count=0;audited=0
    for k in L.KEYS:
        w,r,d=worlds[k];tasks,cases,ops,pubs=raw[k]
        for tid,t in r['tasks'].items():
            evs=[]
            for p in pubs:
                if p['subject_id']==tid:
                    s=p['summary'];evs.append({'id':s['event_id'],'event_type':'TaskStatusChanged','organization_id':r['organization_id'],'aggregate_type':'task','aggregate_id':tid,'created_at':s['occurred_at'],'payload':{'from':s['from'],'to':s['to']}})
            detail={'task_id':tid,'organization_id':r['organization_id'],'status':tasks[tid]['status'],'timeline':evs}
            hist=C.verify_task_history(tid,r,detail,pubs);event_count+=len(hist);audited+=1
            if 'detour' in plan[k][t['checkpoint']][t['step_ref']]:
                assert ('IN_PROGRESS','ON_HOLD') in hist and ('ON_HOLD','IN_PROGRESS') in hist;detours+=1
            # Rejected missing native event, foreign org, and mismatch.
            alter=copy.deepcopy(detail);alter['timeline'].pop();fail(lambda:C.verify_task_history(tid,r,alter,pubs))
            alter=copy.deepcopy(detail);alter['timeline'][0]['organization_id']='other';fail(lambda:C.verify_task_history(tid,r,alter,pubs))
            alter=copy.deepcopy(detail);alter['timeline'][0]['payload']['to']='FAILED';fail(lambda:C.verify_task_history(tid,r,alter,pubs))
    assert audited==153 and detours==13 and event_count==total['verified_events']
    print(f'PASS deterministic offline campaign: 13 Worlds, 70 resolved stages, 153 terminal tasks, {detours} detours, {event_count} corroborated fixture events, {bucket} rounds')
    print('PASS 459 event-history rejections + pending/failed/sequence/pause/plan guards; finished rerun is read-only')
if __name__=='__main__':main()
