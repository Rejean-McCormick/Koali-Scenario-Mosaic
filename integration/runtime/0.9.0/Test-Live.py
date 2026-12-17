"""Offline deterministic checks. No live services; fixture IDs are synthetic."""
import copy, importlib.util, json, pathlib, uuid, tempfile, subprocess, sys
p=pathlib.Path(__file__).resolve().parent
spec=importlib.util.spec_from_file_location('live090',p/'Live.py')
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
def uid(name):return str(uuid.uuid5(uuid.NAMESPACE_URL,'test-only:'+name))
def rejects(fn):
    try:fn()
    except (ValueError,RuntimeError,KeyError,TypeError):return
    raise AssertionError('Expected rejection')
def fixture():
    reg={'universe':m.UNIVERSE,'routes':[]};b={'universe':m.UNIVERSE,'worlds':[]};raw={}
    for i,d in enumerate(m.STORY):
        k=d['world_key']; org=uid(k);base={'organization_id':org,'slug':k+'-050','world_id':i+1,'release_id':100+i,'release':1,'checksum':'test-only'}
        w={**base,'key':k,'workflow':{'state':'verified'},'checkpoints':[]}
        r={**base,'world_key':k,'tasks':{}}
        tasks={};cases={};ops=[];pubs=[]
        for j,c in enumerate(d['checkpoints']):
            cp=c['key'];cid=uid(k+cp);cc={'checkpoint':cp,'case_id':cid,'topic_id':j+1,'tasks':[]};w['checkpoints'].append(cc)
            cases[cid]={'status':'in_progress' if j==0 else 'open'}
            for t in c['tasks']:
                step=t['step'];tid=uid(step);cc['tasks'].append({'id':tid,'step':step})
                r['tasks'][tid]={'case_id':cid,'topic_id':str(j+1),'checkpoint':cp,'step_ref':step}
                tasks[tid]={'status':'ESCALATED' if j==0 else 'PENDING','title':t['title']}
                if j==0:
                    for z,(fr,to) in enumerate([('PENDING','IN_PROGRESS'),('IN_PROGRESS','ESCALATED')]):
                        eid=uid(step+str(z));oid=uid(eid);ref='ksm:task-event:'+eid;idx=len(pubs)+1
                        s={'kind':'TaskStatusChanged','event_id':eid,'world_key':k,'task_id':tid,'case_id':cid,'topic_id':str(j+1),'step_ref':step,'release_id':str(100+i),'from':fr,'to':to,'occurred_at':f'2026-01-01T00:00:0{z}Z'}
                        pubs.append({'id':idx,'subject_id':tid,'external_reference':ref,'operation_id':oid,'summary':s,'checkpoint':cp,'published_at':s['occurred_at']})
                        ops.append({'id':oid,'organization_id':org,'provider':'konnaxion','operation':'ksm_publish_task_status_v1','external_reference':ref,'subject_id':tid,'status':'SUCCEEDED','request_metadata':{'external_reference':ref},'idempotency_key':'ksm-event:'+eid,'receipt':{'data':{'impact_publication_id':idx}}})
        reg['routes'].append(r);b['worlds'].append(w);raw[k]=(tasks,cases,ops,pubs)
    return reg,b,raw
def main():
    reg,b,raw=fixture();rows=m.validate_registry(reg,b)
    results=[m.reconcile(*rows[k],*raw[k]) for k in m.KEYS]
    totals=m.summarize(results)
    assert (totals['worlds'],totals['checkpoints'],totals['tasks'],totals['verified_events'])==(13,70,153,54)
    assert totals['task_status']=={'ESCALATED':27,'PENDING':126} and totals['verified_checkpoints']==0
    for key in ['organization_id','release_id','checksum']:
        altered=copy.deepcopy(reg);altered['routes'][0][key]='foreign';rejects(lambda:m.validate_registry(altered,b))
    altered=copy.deepcopy(reg);tid=next(iter(altered['routes'][0]['tasks']));altered['routes'][0]['tasks'][tid]['case_id']='foreign';rejects(lambda:m.validate_registry(altered,b))
    for k in m.KEYS:
        w,r,d=rows[k];ts,cs,ops,pubs=raw[k]
        other=copy.deepcopy(ops);other[0]['organization_id']='foreign';rejects(lambda:m.reconcile(w,r,d,ts,cs,other,pubs))
        other=copy.deepcopy(ops);other[0]['receipt']['data']['impact_publication_id']=999;rejects(lambda:m.reconcile(w,r,d,ts,cs,other,pubs))
        other=copy.deepcopy(pubs);other[0]['summary']['topic_id']='999';rejects(lambda:m.reconcile(w,r,d,ts,cs,ops,other))
        other=copy.deepcopy(ops);other[1]['status']='RUNNING';other[1]['external_reference']=None;v=m.reconcile(w,r,d,ts,cs,other,pubs);assert v['verified_events']==len(pubs)-1 and any(not t['proof'] for t in v['checkpoints'][0]['tasks'])
        future=copy.deepcopy(ts)
        for t in w['checkpoints'][0]['tasks']:future[t['id']]['status']='COMPLETED'
        v=m.reconcile(w,r,d,future,cs,ops,pubs);assert v['checkpoints'][0]['state']!='verified'
        # Actual matched COMPLETED event is required, not only Orgo status.
        o2=copy.deepcopy(ops);p2=copy.deepcopy(pubs)
        for t in w['checkpoints'][0]['tasks']:
            original=next(x for x in p2 if x['subject_id']==t['id'])
            pub=copy.deepcopy(original);pub['id']=len(p2)+1;eid=uid(t['id']+'done');oid=uid(eid);pub['external_reference']='ksm:task-event:'+eid;pub['operation_id']=oid;pub['summary'].update(event_id=eid,**{'from':'ESCALATED','to':'COMPLETED'},occurred_at='2026-01-01T00:00:03Z');p2.append(pub)
            op=copy.deepcopy(o2[0]);op.update(id=oid,subject_id=t['id'],external_reference=pub['external_reference'],request_metadata={'external_reference':pub['external_reference']},idempotency_key='ksm-event:'+eid,receipt={'data':{'impact_publication_id':pub['id']}});o2.append(op)
        v=m.reconcile(w,r,d,future,cs,o2,p2);assert v['checkpoints'][0]['state']=='verified'
    # Verify link is additive and idempotent for LF/CRLF/BOM and rejects changed layout.
    for nl,bom in [('\n',b''),('\r\n',b''),('\r\n',b'\xef\xbb\xbf')]:
        with tempfile.TemporaryDirectory() as td:
            path=pathlib.Path(td)/'src/pages/[lang]/worlds/index.astro';path.parent.mkdir(parents=True)
            original=bom+nl.join(['---','const locale = Astro.params.lang;','---','<BaseLayout title="X">','  <section>Original dashboard</section>','</BaseLayout>','']).encode()
            path.write_bytes(original);subprocess.run([sys.executable,str(p/'Link-Mosaic.py'),td],check=True,capture_output=True)
            first=path.read_bytes();assert original.replace(b'<BaseLayout title="X">',b'<BaseLayout title="X">')!=first and b'Original dashboard' in first and b'import.meta.env.DEV' in first
            assert path.with_name(path.name+'.ksm090.bak').read_bytes()==original
            subprocess.run([sys.executable,str(p/'Link-Mosaic.py'),td],check=True,capture_output=True);assert path.read_bytes()==first
    print('PASS 13/70/153 fixture; 54 receipts; escalation not completion; 65 negative/positive event-scope checks; additive LF/CRLF/BOM link.')
    if len(sys.argv)>1:
        pathlib.Path(sys.argv[1]).write_text(json.dumps({'phase':'ready','captured_at':'2026-01-01T00:00:03Z','progress':'','worlds':results,'totals':totals}),encoding='utf8')
if __name__=='__main__':main()
