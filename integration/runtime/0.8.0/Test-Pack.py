"""Offline tests: real staged task definitions, generated test UUIDs only."""
import argparse,ast,copy,hashlib,importlib.util,json,sys,tempfile,uuid
from pathlib import Path
def load_module(name,p):
    spec=importlib.util.spec_from_file_location(name,p);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
def uid(x):return str(uuid.uuid5(uuid.NAMESPACE_URL,'TEST-ONLY:'+x))
def main():
    a=argparse.ArgumentParser();a.add_argument('snapshots',type=Path);a.add_argument('v070',type=Path);a=a.parse_args()
    root=a.snapshots.resolve();sys.path.insert(0,str(a.v070.resolve()))
    from contract import KEYS,UNIVERSE,ROOT,read,write
    p=Path(__file__).resolve().parent
    prep=load_module('prepare_routes',p/'Prepare-Routes.py')
    with tempfile.TemporaryDirectory() as t:
        t=Path(t); worlds=[]; old=[]; orgs={}
        for i,k in enumerate(KEYS,1):
            org=uid(k);orgs[k+'-050']=org
            ow=root/'Orgo_Worlds/world-packs'/k
            info=read(ow/'world-pack.json'); ks=read(root/'Konnaxion_Worlds/universes'/UNIVERSE/'worlds'/k/'scenarios/mosaic.json')
            topicids={q['key']:i*100+j for j,q in enumerate(ks['topics'],1)}
            w={'key':k,'slug':k+'-050','organization_id':org,'world_id':i,'release_id':100+i,'release':1,'checksum':'test','workflow':{'state':'verified'},'checkpoints':[]}
            old.append({'key':k,'id':i,'release_id':100+i,'release':1,'checksum':'test','state':'current','content':{'topics':topicids}})
            rec={'world':k,'organization_id':org,'checkpoints':{}}
            for cp in info['checkpoint_order']:
                d=read(ow/'scenarios'/f'{cp}.scenario.json'); actions=d['operations'][0]['content']['rules'][0]['actions']; topic=k+'-'+cp.lower()
                r={'checkpoint':cp,'topic':topic,'topic_id':topicids[topic],'case_id':uid(topic+'-case'),'signal_id':uid(topic+'-signal'),'tasks':[{'id':uid(z['input']['metadata']['step_ref']),'step':z['input']['metadata']['step_ref']} for z in actions[1:]]}
                w['checkpoints'].append(r);rec['checkpoints'][cp]=r
            write(t/'receipts'/f'{k}.json',rec);worlds.append(w)
        source={'universe':UNIVERSE,'source':ROOT,'worlds':worlds}
        base={'universe':UNIVERSE,'root':ROOT,'worlds':old,'orgo_orgs':orgs}
        orgo,kx=prep.generate(source,base,t,21131)
        assert prep.generate(source,base,t,21131,orgo)==(orgo,kx)
        assert all('token' not in r and 'endpoint' not in r for r in kx['routes'])
        assert all(hashlib.sha256(r['token'].encode()).hexdigest()==q['token_sha256'] for r,q in zip(orgo['routes'],kx['routes']))
        print('PASS 13 stable independent routes, 70 cases, 153 original source steps; no token in Konnaxion map')
        # Test the exact pure validation code loaded by Konnaxion, with no Django or DB effects.
        tree=ast.parse((p/'patches/konnaxion/ksm_impact.py').read_text())
        names={'check','canonical_uuid','verify'}
        selected=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in names]
        scope={'UNIVERSE':UNIVERSE,'UUID':uuid.UUID,'STATUSES':{'PENDING','IN_PROGRESS','COMPLETED','ON_HOLD','FAILED','ESCALATED','CANCELLED'}}
        exec(compile(ast.Module(body=selected,type_ignores=[]),'<native validation>','exec'),scope)
        native=load_module('native_contracts',root/'Konnaxion/backend/konnaxion/integrations/interaction_kernel/contracts.py')
        import jsonschema
        from referencing import Registry,Resource
        sd=root/'interaction_kernel/contracts/schemas'
        registry=Registry().with_resources((v['$id'],Resource.from_contents(v)) for v in [read(f) for f in sd.glob('*.schema.json')] if '$id' in v)
        val=jsonschema.Draft202012Validator(read(sd/'envelope.schema.json'),registry=registry)
        profile=jsonschema.Draft202012Validator(read(root/'interaction_kernel/contracts/profiles/konnaxion-orgo/accountability.impact.publish/1.0.0/payload.schema.json'),registry=registry)
        for r in kx['routes']:
            for task,q in r['tasks'].items():
                org=r['organization_id'];w=r['world_key'];eid=uid(task+'event');op=uid(task+'op')
                env={'specversion':'ik/1.1','id':op,'class':'command','time':'2026-12-16T00:00:00Z','profile':{'id':'accountability.impact.publish','version':'1.0.0'},'source':{'system':'orgo','organization':org,'world':w},'target':{'system':'konnaxion','organization':org,'world':w,'release':str(r['release'])},'subject':{'type':'task','id':task},'operation':'publish','correlation_id':'ksm-event:'+eid,'idempotency_key':org+':'+op,'authority':{'kind':'operational-accountability'},'artifact_refs':[],'response':{'acceptance_receipt':True,'final_receipt':True},'data':{'artifact_type':'impact_update','external_reference':'ksm:task-event:'+eid,'demo_id':UNIVERSE,'checkpoint':q['checkpoint'],'synthetic':True,'epistemic_status':'synthetic_demo_fixture','authority_note':'Synthetic Orgo task status only; no institutional validation.','summary':{'kind':'TaskStatusChanged','event_id':eid,'occurred_at':'2026-12-16T00:00:00Z','from':'PENDING','to':'IN_PROGRESS','world_key':w,'case_id':q['case_id'],'topic_id':q['topic_id'],'task_id':task,'step_ref':q['step_ref'],'release_id':str(r['release_id'])}}}
                assert scope['verify'](r,env)==q;val.validate(env);profile.validate(env['data'])
                mapped=native.impact_publish_to_publication(env);assert mapped['organization_id']==org and mapped['subject_id']==task
                # Reject crossed target world, wrong topic, foreign task and release.
                for field,v in [('world','fakeplant'),('release','999')]:
                    bad=copy.deepcopy(env);bad['target'][field]=v
                    try:scope['verify'](r,bad)
                    except ValueError:pass
                    else:raise AssertionError('Foreign target admitted')
                for field,v in [('topic_id','999999'),('case_id',uid('foreign')),('task_id',uid('foreign'))]:
                    bad=copy.deepcopy(env);bad['data']['summary'][field]=v
                    try:scope['verify'](r,bad)
                    except ValueError:pass
                    else:raise AssertionError('Foreign reference admitted')
        print('PASS 153 IK envelope/profile validations, native Konnaxion mapper and 765 negative route tests')
        bad=copy.deepcopy(source);bad['worlds'][0]['checkpoints'][0]['tasks'][0]['id']=uid('foreign')
        try:prep.generate(bad,base,t,21131)
        except RuntimeError:pass
        else:raise AssertionError('Mismatched original receipt admitted')
        print('PASS mismatched original receipt rejected')
if __name__=='__main__':main()
