"""Offline qualification against the supplied snapshots (test IDs, never deployed)."""
import argparse, importlib.util, json, tempfile, uuid
from pathlib import Path
from types import SimpleNamespace
import Integrate as m
from contract import *

def uid(name):return str(uuid.uuid5(uuid.NAMESPACE_URL,'TEST-ONLY:'+name))
def main():
    p=argparse.ArgumentParser();p.add_argument('snapshots',type=Path);a=p.parse_args()
    root=a.snapshots.resolve();ow=root/'Orgo_Worlds';kw=root/'Konnaxion_Worlds'
    with tempfile.TemporaryDirectory() as tmp:
        m.OLD=Path(tmp)/'old';m.DATA=Path(tmp)/'data'
        rows=[];orgs={}
        for i,k in enumerate(KEYS,1):
            src=ow/'world-packs'/k;wp=read(src/'world-pack.json')
            slug=k+'-050';org=uid(slug);orgs[slug]=org
            ks=read(kw/'universes'/UNIVERSE/'worlds'/k/'scenarios/mosaic.json')
            ids={t['key']:i*100+j for j,t in enumerate(ks['topics'],1)}
            rows.append({'key':k,'id':i,'release_id':100+i,'release':1,'state':'current','checksum':'test-only','content':{'topics':ids}})
            plan={'key':k,'slug':slug,'title':wp['world']['title'],'checkpoints':[]};rec={'world':k,'organization':slug,'organization_id':org,'verified_at':'TEST','checkpoints':{}}
            for cp in wp['checkpoint_order']:
                path=src/'scenarios'/f'{cp}.scenario.json';ops=read(path)['operations'];acts=ops[0]['content']['rules'][0]['actions']
                topic=k+'-'+cp.lower()
                steps=[v['input']['metadata']['step_ref'] for v in acts[1:]]
                plan['checkpoints'].append({'checkpoint':cp,'topic':topic,'sha256':digest(path),'title':ops[1]['input']['title'],'steps':steps})
                rec['checkpoints'][cp]={'case_id':uid(topic+'-case'),'signal_id':uid(topic+'-signal'),'tasks':[{'id':uid(step),'step':step,'title':step,'status':'PENDING'} for step in steps]}
            write(m.OLD/'plans'/f'{k}.json',plan);write(m.OLD/'receipts'/f'{k}.json',rec)
        write(m.OLD/'final-receipt.json',{'universe':UNIVERSE,'version':VERSION,'root':ROOT,'worlds':rows,'orgo_orgs':orgs,'case_count':70,'task_count':153,'other_registry_unchanged':True})
        worlds=m.bindings(SimpleNamespace(orgo_worlds=ow),{'target':rows})
        route={'code':'synthetic-test-code','label':'1.11','type':'governance_decision','category':'request','severity':'MODERATE'}
        allrules=[]; allids=[]
        for w in worlds:
            wf=m.workflow(w,route);w['workflow']={'state':'planned'}
            assert len(wf['rules'])==len(w['checkpoints'])
            assert m.stage_status(w['checkpoints'],0)=='Prêt'
            for i,c in enumerate(w['checkpoints']):
                r=wf['rules'][i]
                assert r['match']['metadata']['execution_scope']==m.scope_for(w,c)
                assert [act['target'] for act in r['actions']]==[t['id'] for t in c['tasks']]
                assert all(act['type']=='UPDATE_TASK' and act['input']['status']=='IN_PROGRESS' for act in r['actions'])
                assert m.stage_status(w['checkpoints'],i)==('Prêt' if i==0 else 'Attente des étapes précédentes')
                allids.extend(a['target'] for a in r['actions']); allrules.append(r)
            for t in w['checkpoints'][0]['tasks']:t['status']='COMPLETED'
            assert m.stage_status(w['checkpoints'],0)=='Terminé'
            assert m.stage_status(w['checkpoints'],1)=='Prêt'
        assert len(allrules)==70 and len(allids)==len(set(allids))==153
        # Negative tests on exact metadata; independent local equality check.
        for r in allrules:
            meta=r['match']['metadata']
            assert sum(r2['match']['metadata']==meta for r2 in allrules)==1
            assert not any(r2['match']['metadata']=={**meta,'execution_scope':{**meta['execution_scope'],'world_key':'fakeplant'}} for r2 in allrules)
        # Native Konnaxion builder, actual IK envelope contract.
        import jsonschema
        source=root/'Konnaxion/backend/konnaxion/integrations/interaction_kernel/contracts.py'
        spec=importlib.util.spec_from_file_location('native_contracts',source);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
        # Build an offline registry from the attached local schema files.
        # Registry default retrieval is denied; never dereference schema IDs on the network.
        from referencing import Registry, Resource
        schema_dir=root/'interaction_kernel/contracts/schemas'
        schema=read(schema_dir/'envelope.schema.json')
        registry=Registry().with_resources((doc['$id'],Resource.from_contents(doc)) for doc in (read(f) for f in schema_dir.glob('*.schema.json')) if '$id' in doc)
        validator=jsonschema.Draft202012Validator(schema,registry=registry)
        profile=jsonschema.Draft202012Validator(read(root/'interaction_kernel/contracts/profiles/konnaxion-orgo/governance.decision.execute/1.0.0/payload.schema.json'),registry=registry)
        for w in worlds:
            for c in w['checkpoints']:
                env=mod.build_decision_execute_envelope(decision_id='1',revision='1',artifact_digest='a'*64,source_world=w['key'],source_release=w['release'],target_organization=w['organization_id'],target_world=w['key'],effective_at='2026-12-16T00:00:00Z',execution_scope=m.scope_for(w,c))
                validator.validate(env)
                profile.validate(env['data'])
                assert env['source']==m.workflow(w,route)['rules'][0]['match']['metadata']['source']
        # Refuse mismatched release and native UUID collision.
        altered=json.loads(json.dumps(rows));altered[0]['release_id']+=1
        try:m.bindings(SimpleNamespace(orgo_worlds=ow),{'target':altered})
        except RuntimeError:pass
        else:raise AssertionError('Stale release accepted')
        recpath=m.OLD/'receipts'/f'{KEYS[0]}.json';rec=read(recpath);rec['checkpoints']['T0']['tasks'][0]['id']=rec['checkpoints']['T0']['case_id'];write(recpath,rec)
        try:m.bindings(SimpleNamespace(orgo_worlds=ow),{'target':rows})
        except RuntimeError:pass
        else:raise AssertionError('Duplicate ID accepted')
        m.render(worlds,route,21110,21130)
        assert (m.DATA/'public-local/index.html').read_text().count('<article>')==13
    print('PASS: 13 real source packs, 70 isolated workflow rules, 153 unique synthetic test task IDs')
    print('PASS: dependency display, foreign-World negative matches, stale release and ID collision rejection')
    print('PASS: 70 envelopes generated by the supplied native Konnaxion IK builder validate against supplied IK envelope and payload schemas')
    print('PASS: generated local dashboard, 13 cards')
    print('LIMIT: no running Django/Celery/Orgo instance or Windows PS7 here; native execution and PowerShell installation not live-tested.')
if __name__=='__main__': main()
