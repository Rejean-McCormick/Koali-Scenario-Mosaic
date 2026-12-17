"""Offline native-contract simulation only; fixture events never written to an owner."""
import copy,datetime,importlib.util,json,pathlib,sys,uuid,types,re
P=pathlib.Path(__file__).resolve().parent
def load(name,p):
    s=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(s);s.loader.exec_module(m);return m
C=load('campaign100',P/'Campaign-101.py')
L=load('live090_test',C.LIVE/'Live.py')
F=load('fixture090',C.LIVE/'Test-Live.py')
def uid(s):return str(uuid.uuid5(uuid.NAMESPACE_DNS,'offline-campaign:'+str(s)))
def fail(fn):
    try:fn()
    except (RuntimeError,KeyError,ValueError,TypeError):return
    raise AssertionError('Expected rejection')
def main(pressure=False):
    plan=C.validate_plan(L.STORY);reg,b,raw=F.fixture();worlds=L.validate_registry(reg,b)
    for k in L.KEYS:
        tasks,cases,ops,pubs=raw[k]
        for v in tasks.values():v['revision']=0
        for v in cases.values():v['revision']=0
    counter=0
    def event(k,tid,new):
        nonlocal counter
        w,r,d=worlds[k];tasks,cases,ops,pubs=raw[k];row=tasks[tid];old=row['status'];ref=r['tasks'][tid]
        assert new in ({'IN_PROGRESS'} if old=='PENDING' else L.TRANSITIONS[old] | ({'ESCALATED'} if old=='IN_PROGRESS' and pressure else set()))
        counter+=1;eid=uid('event'+str(counter));oid=uid('op'+str(counter));ext='ksm:task-event:'+eid
        stamp=(datetime.datetime(2026,2,1,tzinfo=datetime.timezone.utc)+datetime.timedelta(seconds=counter)).isoformat().replace('+00:00','Z');idx=len(pubs)+1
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
    pressured=set()
    for bucket in range(1,51):
        moves=0
        for k in L.KEYS:
            tasks,cases,ops,pubs=raw[k]
            if pressure:
                for tid,ref in worlds[k][1]['tasks'].items():
                    if tasks[tid]['status']=='IN_PROGRESS' and 'detour' in plan[k][ref['checkpoint']][ref['step_ref']] and tid not in pressured:
                        # Recreate the 0.10.0 feedback loop, plus a >100-event history.
                        for _ in range(52):
                            event(k,tid,'ESCALATED');event(k,tid,'IN_PROGRESS')
                        if L.KEYS.index(k)%2==0:event(k,tid,'ESCALATED')
                        pressured.add(tid)
            row=read(k);a=C.decide(row,plan[k])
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
            # Exercise actual pagination helper, including the native 100-event cap.
            source=list(reversed(evs))
            def request(api,path):
                assert path.startswith(f'work/task/{tid}/timeline?limit=100&offset=')
                offset=int(path.rsplit('=',1)[1]);return {'items':source[offset:offset+100],'total':len(source)}
            native=types.SimpleNamespace(request=request)
            detail['timeline']=C.read_task_history(native,None,tid,r['organization_id'])
            assert detail['timeline']==source
            hist=C.verify_task_history(tid,r,detail,pubs);event_count+=len(hist);audited+=1
            if 'detour' in plan[k][t['checkpoint']][t['step_ref']]:
                if pressure:
                    assert len(hist)>100 and ('IN_PROGRESS','ESCALATED') in hist and ('IN_PROGRESS','ON_HOLD') not in hist
                else:
                    assert ('IN_PROGRESS','ON_HOLD') in hist and ('ON_HOLD','IN_PROGRESS') in hist;detours+=1
            # Rejected missing native event, foreign org, and mismatch.
            alter=copy.deepcopy(detail);alter['timeline'].pop();fail(lambda:C.verify_task_history(tid,r,alter,pubs))
            alter=copy.deepcopy(detail);alter['timeline'][0]['organization_id']='other';fail(lambda:C.verify_task_history(tid,r,alter,pubs))
            alter=copy.deepcopy(detail);alter['timeline'][0]['payload']['to']='FAILED';fail(lambda:C.verify_task_history(tid,r,alter,pubs))
    assert audited==153 and detours==(0 if pressure else 13) and event_count==total['verified_events']
    assert len(pressured)==(13 if pressure else 0)
    print(f'PASS offline campaign pressure={pressure}: 13 Worlds, 70 resolved stages, 153 terminal tasks, {detours} detours, {event_count} corroborated fixture events, {bucket} rounds')
    print('PASS 459 event-history rejections + pending/failed/sequence/pause/plan guards; finished rerun is read-only')
def pagination_rejections():
    tid=uid('task');org=uid('org')
    ev={'id':uid('event'),'organization_id':org,'aggregate_type':'task','aggregate_id':tid}
    for payload in ({'items':[ev,ev],'total':2}, {'items':[ev],'total':2}, {'items':[dict(ev,organization_id='foreign')],'total':1}):
        fake=types.SimpleNamespace(request=lambda api,path,payload=payload:payload)
        fail(lambda:C.read_task_history(fake,None,tid,org))
    print('PASS pagination rejects duplicates, truncation, and foreign scope')
if __name__=='__main__':
    main();main(True);pagination_rejections()
