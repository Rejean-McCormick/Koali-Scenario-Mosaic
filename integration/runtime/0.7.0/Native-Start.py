# Loaded only inside a fresh Konnaxion management-shell process.
# No permanent settings changes, broker submission or shared worker credential.
import json, os
from django.conf import settings
from django.test.utils import override_settings
from django.utils import timezone
from konnaxion.worlds.services.tasks import world_release_scope
from konnaxion.ethikos.models import DecisionRecord, EthikosTopic, InteractionEmission
from konnaxion.ethikos.tasks import deliver_interaction_emission_task as task
from konnaxion.integrations.interaction_kernel.services import publish_decision_record, enqueue_decision_execution
from konnaxion.integrations.interaction_kernel.transport import _validated_target_url

def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)

p=json.loads(os.environ['KSM_NATIVE_REQUEST'])
token=os.environ.pop('KSM_NATIVE_TOKEN')
key=p['world']; cp=p['checkpoint']; scope=p['scope']; org=p['organization_id']
check(scope['universe_key']=='koali-scenario-mosaic' and scope['world_key']==key and scope['checkpoint']==cp and scope['action']=='start_synthetic_review' and scope['organization_id']==org and scope['release_id']==str(p['release_id']) and scope['topic_id']==str(p['topic_id']), 'Wrong scope')
check(settings.DEBUG and _validated_target_url(p['url'])==p['url'] and p['url'].startswith('http://127.0.0.1:'), 'Local DEBUG transport required')
# Configure this transient Celery app before enqueue. Native on_commit callback
# calls Task.delay; eager execution must stay in this process.
task.app.conf.update(task_always_eager=True, task_eager_propagates=False, task_store_eager_result=False)
check(task.app.conf.task_always_eager is True, 'Eager local task unavailable')
title=f'[KSM synthetic 0.7] {key}/{cp} — start review'
desc='Explicit local operator request to start synthetic review tasks only. Not an institutional decision, vote, validation, or action upon real persons.'
with override_settings(IK_ORGO_INTERACTIONS_URL=p['url'], IK_ORGO_TOKEN=token, IK_DELIVERY_MAX_ATTEMPTS=1, IK_HTTP_TIMEOUT_SECONDS=30):
    with world_release_scope(world_id=p['world_id'],release_id=p['release_id'],require_current=True) as release:
        w=release.world
        check(w.key==key and w.universe.key=='koali-scenario-mosaic' and w.visibility=='private' and release.seed_version=='0.5.0' and release.seed_checksum==p['checksum'], 'Native release mismatch')
        topic=EthikosTopic.objects.get(pk=p['topic_id'])
        check(topic.title==p['topic_title'], 'Topic mismatch')
        records=list(DecisionRecord.objects.filter(topic=topic,title=title))
        check(len(records)<=1,'Duplicate synthetic decision; inspect')
        if records:
            dr=records[0]
            check(dr.description==desc and dr.status==DecisionRecord.STATUS_PUBLISHED and dr.created_by_id is None, 'Decision conflict')
        else:
            check(p['allow_create'] is True,'Prior start not found; no new decision authorized')
            dr=DecisionRecord.objects.create(topic=topic,title=title,description=desc,status=DecisionRecord.STATUS_CLOSED,closed_at=timezone.now(),baseline_result_json={},reading_result_refs=[])
            dr=publish_decision_record(decision_id=dr.pk)
        if not p['allow_create']:
            check(InteractionEmission.objects.filter(subject_type='decision',subject_id=str(dr.pk),target_organization=org,target_world=key).exists(), 'No previous native emission; no new command authorized')
        em=enqueue_decision_execution(decision_id=dr.pk,target_organization=org,target_world=key,execution_scope=scope)
        eid=em.pk
    # Resume only an untouched queued emission if the prior process stopped
    # between commit and callback. Never construct a second one.
    with world_release_scope(world_id=p['world_id'],release_id=p['release_id'],require_current=True):
        pending=InteractionEmission.objects.get(pk=eid)
        resume=pending.status=='queued' and pending.attempts==0
    if resume:
        task.apply(args=(eid,),kwargs={'world_id':p['world_id'],'release_id':p['release_id']},throw=False)
    # Native delivery on commit is synchronous and does not use the broker.
    # Never retry a dead emission automatically; reconcile with native receipts.
    with world_release_scope(world_id=p['world_id'],release_id=p['release_id'],require_current=True):
        em=InteractionEmission.objects.get(pk=eid)
        check(em.target_organization==org and em.target_world==key and em.envelope_json['data']['execution_scope']==scope,'Emission scope differs')
        result={'decision_id':dr.pk,'emission_id':em.pk,'interaction_id':str(em.interaction_id),'status':em.status,'error_code':em.last_error_code,'receipt':em.acceptance_receipt_json or em.receipt_json}
print('KSM_JSON '+json.dumps(result,default=str))
