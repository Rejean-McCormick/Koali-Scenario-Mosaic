# Native read-only release-local evidence, executed by Konnaxion manage.py shell.
import json
from django.db import connection,transaction
from konnaxion.ethikos.ksm_impact import load_routes,verify,UNIVERSE
from konnaxion.ethikos.models import OrgoImpactPublication
from konnaxion.worlds.models import WorldRelease
from konnaxion.worlds.resolver import runtime_from_release
from konnaxion.worlds.db import world_db_scope
out={}
for route in load_routes()['routes']:
    with transaction.atomic():
        with connection.cursor() as c:c.execute('SET TRANSACTION READ ONLY')
        rel=WorldRelease.objects.select_related('world__universe').get(pk=route['release_id'],world_id=route['world_id'])
        if not (rel.world.key==route['world_key'] and rel.world.universe.key==UNIVERSE and rel.world.current_release_id==rel.pk and rel.status=='current' and rel.seed_checksum==route['checksum']):
            raise RuntimeError('Release changed')
        with world_db_scope(runtime_from_release(rel)):
            rows=[]
            for pub in OrgoImpactPublication.objects.filter(demo_id=UNIVERSE,organization_id=route['organization_id']).order_by('published_at'):
                env=pub.request_json
                verify(route,env)
                assert pub.external_reference==env['data']['external_reference'] and pub.status=='published'
                rows.append({'id':pub.pk,'external_reference':pub.external_reference,'operation_id':env['id'],'subject_id':pub.subject_id,'summary':env['data']['summary'],'checkpoint':pub.checkpoint,'published_at':pub.published_at})
            out[route['world_key']]=rows
print('KSM_JSON '+json.dumps(out,default=str))
