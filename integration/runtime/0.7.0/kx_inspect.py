# Executed in the native Django management shell; read-only ORM and native pack checks.
import json, os
from pathlib import Path
from django.conf import settings
from django.db import connection, transaction
from collections import Counter
from konnaxion.worlds.db import world_db_scope
from konnaxion.worlds.resolver import runtime_from_release
from konnaxion.ethikos.models import EthikosTopic, EthikosArgument, ArgumentSource
from konnaxion.worlds.models import Universe, World, WorldRelease, WorldPersonaBridge
from konnaxion.worlds.services.seed_packs import discover_seed_pack_catalog, seed_root
from konnaxion.worlds.services.universe_packs import get_universe_pack, universe_seed_root, _current_matches, _matching_ready_release
u='koali-scenario-mosaic'; v='0.5.0'
keys=json.loads(os.environ['KSM_KEYS'])
root=Path(os.environ['KSM_KX_WORLDS']).resolve()/'universes'
assert settings.KONNAXION_WORLDS_SCENARIO_IMPORTER=='config.world_adapters.import_world_scenario', 'Native host importer not configured'
assert seed_root().resolve()==universe_seed_root().resolve()==root, 'Unexpected Konnaxion seed root'
with transaction.atomic():
    with connection.cursor() as c:
        c.execute('SET TRANSACTION READ ONLY')
        c.execute('SELECT current_database()'); db=c.fetchone()[0]
    pack=get_universe_pack(u,v)
    assert pack.manifest_path.resolve()==root/u/'universe.yaml' and pack.visibility=='private' and not pack.relations and not pack.subscriptions
    assert [r['world_key'] for r in pack.worlds]==keys
    cat=discover_seed_pack_catalog(persist=False)
    for key in keys:
        assert cat.resolve(key,v).manifest_path.resolve()==root/u/'worlds'/key/'world.yaml', 'Wrong native seed manifest'
    outside=list(World.objects.exclude(universe__key=u).order_by('key').values('key','universe__key','id','current_release_id','visibility','status'))
    other_universes=list(Universe.objects.exclude(key=u).order_by('key').values('key','id','default_world_id','status','visibility'))
    assert not any(r['key'] in keys for r in outside), 'Collision with another Universe'
    target=Universe.objects.filter(key=u).first()
    rows=[]
    if target:
        assert target.visibility=='private' and target.status=='active', 'Target not private/active'
    ws=World.objects.filter(universe__key=u)
    assert not ws.exclude(key__in=keys).exists(), 'Unexpected World in target Universe'
    for w in ws.order_by('key'):
        s=cat.resolve(w.key,v)
        assert w.visibility=='private' and w.status=='active' and w.parent_world_id is None
        assert not w.releases.exclude(seed_version=v,seed_checksum=s.checksum,seed_pack_key=w.key).exists(), 'Unexpected target release: '+w.key
        if w.current_release_id:
            assert _current_matches(w,s), 'Current release mismatch'
            r=w.current_release; state='current'
        else:
            r=_matching_ready_release(w,s); state='ready' if r else 'pending'
        content=None
        if r:
            # Native release-local topic/argument/source readback, not only a healthy schema.
            expected=s.load_scenarios()
            assert len(expected)==1 and expected[0]['scenario_key']==w.key
            d=expected[0]
            imports=r.validation_report_json.get('imports',[])
            assert imports and imports[0].get('mode')=='host_adapter_import', 'Native domain import not attested'
            bridge=list(WorldPersonaBridge.objects.filter(release=r,persona__world=w).values_list('persona__source_key','bridge_user_id'))
            assert set(k for k,_ in bridge)=={a['key'] for a in d['actors']}, 'Persona bridges missing or unexpected'
            actor=dict(bridge)
            titles={t['key']:t['title'] for t in d['topics']}
            with connection.cursor() as c:
                c.execute('SHOW search_path');saved=c.fetchone()[0]
            with world_db_scope(runtime_from_release(r)):
                trows=list(EthikosTopic.objects.filter(title__in=titles.values()).values('id','title'))
                assert len(trows)==len(titles) and set(t['title'] for t in trows)==set(titles.values()), 'Imported topics missing'
                ids={t['title']:t['id'] for t in trows}
                args=Counter(EthikosArgument.objects.filter(topic_id__in=ids.values()).values_list('topic_id','user_id','content'))
                expected_args=Counter((ids[titles[a['topic']]],actor[a['actor']],a['content']) for a in d['arguments'])
                assert not expected_args-args,'Imported arguments missing'
                a_by_key={a['key']:a for a in d['arguments']}
                sources=Counter(ArgumentSource.objects.filter(argument__topic_id__in=ids.values(),is_removed=False).values_list('argument__topic_id','argument__content','title','citation_text'))
                expected_sources=Counter((ids[titles[a_by_key[z['argument']]['topic']]],a_by_key[z['argument']]['content'],z.get('title',''),z.get('citation_text','')) for z in d['argument_sources'])
                assert not expected_sources-sources,'Imported reference rows missing'
                content={'topics':{k:ids[t] for k,t in titles.items()},'actors':len(actor),'arguments':sum(expected_args.values()),'sources':sum(expected_sources.values())}
            with connection.cursor() as c:
                c.execute("SELECT set_config('search_path', %s, true)",[saved])
        rows.append({'content':content,'key':w.key,'id':w.id,'state':state,'release':r.release_number if r else None,'release_id':r.id if r else None,'checksum':s.checksum})
    out={'db':db,'host':connection.settings_dict.get('HOST'),'universe_id':target.id if target else None,'outside':outside,'other_universes':other_universes,'target':rows}
print('KSM_JSON '+json.dumps(out,default=str))
