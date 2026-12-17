"""Local KSM machine ingress. No global credential or World fallback."""
import hashlib
import hmac
import json
import os
from pathlib import Path
from uuid import UUID
from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from konnaxion.worlds.runtime import get_world_runtime
from konnaxion.worlds.services.tasks import world_release_scope
from konnaxion.worlds.services.schema import assert_runtime_schema_ready
from konnaxion.worlds.models import Universe, WorldRelease
from konnaxion.integrations.interaction_kernel.contracts import error_receipt
from .models import EthikosTopic, OrgoImpactPublication
from .ik_bridge_views import _receive_impact

UNIVERSE='koali-scenario-mosaic'
KEYS=set('ksm-roadworks ksm-ekole ksm-ekole-secondary ksm-university ksm-police-ops ksm-hospital-ops ksm-health-continuity ksm-credentials ksm-vehicle-diagnostics ksm-recipes ksm-math-atlas ksm-news-evidence ksm-jeremie'.split())
STATUSES={'PENDING','IN_PROGRESS','ON_HOLD','COMPLETED','FAILED','ESCALATED','CANCELLED'}
def check(ok):
    if not ok: raise ValueError('KSM scope mismatch')
def load_routes():
    check(settings.DEBUG)
    base=os.environ.get('LOCALAPPDATA')
    check(base)
    p=Path(base)/'Koali/KSM/ik-080/routes.json'
    r=json.loads(p.read_text(encoding='utf-8'))
    check(r['universe']==UNIVERSE and len(r['routes'])==13 and set(x['world_key'] for x in r['routes'])==KEYS)
    check(len({x['organization_id'] for x in r['routes']})==13)
    check(sum(len(x['tasks']) for x in r['routes'])==153 and len({t for x in r['routes'] for t in x['tasks']})==153)
    return r
def canonical_uuid(value):
    return isinstance(value,str) and str(UUID(value))==value
def verify(route,env):
    org=route['organization_id']; w=route['world_key']; rel=str(route['release'])
    check(env['source']=={'system':'orgo','organization':org,'world':w})
    check(env['target']=={'system':'konnaxion','organization':org,'world':w,'release':rel})
    check(env['profile']=={'id':'accountability.impact.publish','version':'1.0.0'} and env['authority']=={'kind':'operational-accountability'})
    check(env['class']=='command' and env['operation']=='publish' and canonical_uuid(env['id']))
    check(env['idempotency_key']==org+':'+env['id'])
    task=env['subject']['id']; check(env['subject']=={'type':'task','id':task} and task in route['tasks'])
    ref=route['tasks'][task]; d=env['data']; s=d['summary']
    check(set(d)=={'artifact_type','external_reference','demo_id','checkpoint','synthetic','epistemic_status','summary','authority_note'})
    check(d['artifact_type']=='impact_update' and d['demo_id']==UNIVERSE and d['synthetic'] is True and d['epistemic_status']=='synthetic_demo_fixture' and d['checkpoint']==ref['checkpoint'])
    check(set(s)=={'kind','event_id','occurred_at','from','to','world_key','case_id','topic_id','task_id','step_ref','release_id'})
    check(s['kind']=='TaskStatusChanged' and s['world_key']==w and s['release_id']==str(route['release_id']) and s['task_id']==task and s['case_id']==ref['case_id'] and s['topic_id']==str(ref['topic_id']) and s['step_ref']==ref['step_ref'])
    check(canonical_uuid(s['event_id']) and d['external_reference']=='ksm:task-event:'+s['event_id'] and s['from'] in STATUSES and s['to'] in STATUSES and s['from']!=s['to'])
    check(isinstance(s['occurred_at'],str) and len(s['occurred_at'])<=40 and d['authority_note']=='Synthetic Orgo task status only; no institutional validation.')
    return ref
def reject(env,code,status):
    return JsonResponse(error_receipt(env if isinstance(env,dict) else None,status='rejected',code=code,retryable=status==503,detail='KSM route or scope not admitted'),status=status)
@csrf_exempt
@require_POST
def ksm_impact_ingress(request):
    env=None
    if not settings.DEBUG: return reject(None,'IK_TARGET_NOT_CONFIGURED',503)
    if len(request.body)>65536: return reject(None,'IK_INVALID_ENVELOPE',400)
    try:
        registry=load_routes()
        env=json.loads(request.body)
        source=env['source']; org=source['organization']
        route=next((x for x in registry['routes'] if x['organization_id']==org),None)
        # Authenticate before selecting any release or reading native records.
        supplied=request.headers.get('Authorization','')
        if route is None or not supplied.startswith('Bearer ') or not hmac.compare_digest(hashlib.sha256(supplied[7:].encode()).hexdigest(),route['token_sha256']):
            return reject(None,'IK_UNAUTHENTICATED',401)
        ref=verify(route,env)
        check(request.headers.get('Idempotency-Key')==env['idempotency_key'])
        check(get_world_runtime() is None)
    except (ValueError,KeyError,TypeError,AttributeError,StopIteration,OSError):
        return reject(None,'IK_UNAUTHORIZED',403)
    try:
        with world_release_scope(world_id=route['world_id'],release_id=route['release_id'],require_current=True) as rel:
            runtime=get_world_runtime(); w=rel.world
            check(w.key==route['world_key'] and w.universe.key==UNIVERSE and w.universe.visibility=='private' and w.visibility=='private' and w.status=='active' and rel.seed_version=='0.5.0' and rel.seed_checksum==route['checksum'])
            assert_runtime_schema_ready(runtime)
            check(EthikosTopic.objects.filter(pk=ref['topic_id']).exists())
            response=_receive_impact(request,expected_org=org,envelope=env)
            if response.status_code==200:
                from django.utils import timezone
                WorldRelease.objects.filter(pk=rel.pk,is_dirty=False).update(is_dirty=True,dirty_since=timezone.now())
            return response
    except ValueError:
        return reject(env,'IK_UNAUTHORIZED',403)
    except Exception:
        # No fallback to public or another release; transient failure may retry.
        return reject(env,'IK_TARGET_NOT_READY',503)
