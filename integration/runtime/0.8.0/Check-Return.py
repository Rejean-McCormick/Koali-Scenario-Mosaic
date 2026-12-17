"""Verify persisted Orgo operations and native World-local Konnaxion impacts."""
import html,http.client,json,os,subprocess,sys,time
from pathlib import Path
HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'0.7.0'
sys.path.insert(0,str(PREV))
from Integrate import Api, canonical, marker, run
from contract import require,read,write,KEYS,UNIVERSE

class ReturnApi(Api):
    def operations(self):
        items=[];offset=0
        for _ in range(50):
            c=http.client.HTTPConnection('127.0.0.1',self.port,timeout=45)
            try:
                c.request('GET',f'/api/v3/integration-operations?limit=100&offset={offset}',headers={'Authorization':'Bearer '+self.token,'X-Orgo-World-Key':self.world['key'],'Accept':'application/json'})
                r=c.getresponse(); status=r.status; payload=json.loads(r.read())
            finally:c.close()
            require(status==200 and payload['ok'] is True,'Native integration read failed')
            v=payload['data'];items.extend(v['items']);offset=v['next_offset']
            if offset is None:return items
        raise RuntimeError('Integration operation pagination limit reached')
def main():
    secret=os.environ.pop('KSM_PASSWORD','');require(len(secret)>=12,'Missing DPAPI credential')
    env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8'}
    kx=Path(r'C:\mycode\Konnaxion\Konnaxion\backend'); orgo=Path(r'C:\mycode\Orgo\Orgo')
    old=HERE.parent/'0.6.0'/'data'; port=read(old/'journal.json')['fingerprint']['apiport']
    actual=run(['docker','compose','port','api','4000'],orgo,env).strip()
    require(actual==f'127.0.0.1:{port}','Orgo API target changed')
    from urllib.parse import urlsplit
    cfg=read(Path(os.environ['LOCALAPPDATA'])/'Koali/KSM/ik-080/orgo-routes.json')
    kxport=urlsplit(cfg['routes'][0]['endpoint']).port
    bindings=read(PREV/'data/bindings.json'); worlds=bindings['worlds']
    require([x['key'] for x in worlds]==KEYS and bindings['universe']==UNIVERSE,'Bad binding list')
    cmd=f'exec(compile(open({str(HERE/"Kx-Readback.py")!r},encoding="utf-8").read(),"Kx-Readback.py","exec"))'
    # Read native Orgo operations first; then Konnaxion (avoids an ordinary delivery race).
    obs={}
    for i,w in enumerate(worlds):
        if i:time.sleep(7)
        with ReturnApi(port,w,secret) as api:
            obs[w['key']]=[x for x in api.operations() if x['provider']=='konnaxion' and x['operation']=='ksm_publish_task_status_v1']
    native=marker(run([kx/'.venv/Scripts/python.exe',kx/'manage.py','shell','--settings=config.settings.local','-c',cmd],kx,env))
    report=[]
    for w in worlds:
        k=w['key']; actual={p['external_reference']:p for p in native[k]}; statuses={}
        for op in obs[k]:
            require(op['organization_id']==w['organization_id'],'Foreign operation')
            s=op['status'];statuses[s]=statuses.get(s,0)+1
            if s=='SUCCEEDED':
                x=actual.get(op['external_reference'])
                require(x is not None and x['operation_id']==op['id'] and x['subject_id']==op['subject_id'] and str(x['id'])==str(op['receipt']['data']['impact_publication_id']),'Native receipt mismatch for '+k)
        t0={t['id'] for t in w['checkpoints'][0]['tasks']}
        # Verify the actual initial launch event for EACH original T0 task.
        matched={op['external_reference'] for op in obs[k] if op['status']=='SUCCEEDED'}
        proven={p['summary']['task_id'] for p in actual.values() if p['external_reference'] in matched and p['checkpoint']=='T0' and p['summary']['from']=='PENDING' and p['summary']['to']=='IN_PROGRESS'}
        report.append({'world':k,'title':w['title'],'statuses':statuses,'t0_expected':len(t0),'t0_verified':len(t0&proven),'publications':list(actual.values()),'topic_ids':{c['checkpoint']:c['topic_id'] for c in w['checkpoints']}})
        print(f'{k}: T0 verified {len(t0&proven)}/{len(t0)}, operations {statuses}, {len(actual)} Konnaxion publications',flush=True)
    allpass=all(x['t0_verified']==x['t0_expected'] and x['t0_expected']>0 and not x['statuses'].get('FAILED',0) for x in report)
    data=HERE/'data';data.mkdir(exist_ok=True);write(data/'return-report.json',{'t0_all_verified':allpass,'worlds':report})
    e=lambda x:html.escape(str(x),quote=True)
    sections=[]
    for x in report:
        lines=[]
        for r in x['publications']:
            s=r['summary'];cp=r['checkpoint'];tid=x['topic_ids'][cp];w=x['world']
            lines.append(f'<li>{e(cp)} · {e(s["step_ref"])} : {e(s["from"])} → {e(s["to"])} · <a href="http://localhost:{kxport}/api/u/{UNIVERSE}/w/{w}/ethikos/topics/{e(tid)}/orgo-impacts/">Preuves du topic</a></li>')
        sections.append(f'<article><h2>{e(x["title"])}</h2><p>T0 : {x["t0_verified"]}/{x["t0_expected"]} retours vérifiés · Orgo {e(x["statuses"])}</p><ul>{"".join(lines)}</ul></article>')
    htmlpath=data/'return-report.html'
    htmlpath.write_text('<!doctype html><html lang="fr"><meta charset="utf-8"><title>KSM — preuves opérationnelles</title><style>body{background:#121b27;color:#f4f6fa;font:16px system-ui;margin:30px}main{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:14px}article{background:#1d2c3e;padding:20px;border-radius:14px}a{color:#99d7ff}li{margin:8px 0}</style><h1>Retours natifs — 13 Worlds</h1><p>Événements synthétiques. Aucun vote, aucune validation institutionnelle.</p><main>'+''.join(sections)+'</main></html>',encoding='utf-8')
    print('Report: '+str(htmlpath))
    if allpass: print('PASS 13 bidirectional T0 Worlds: native Orgo operations + exact Konnaxion World publications')
    else:print('PENDING/FAILED: qualification incomplete. Inspect report; do not replay with the global token.');sys.exit(2)
if __name__=='__main__':
    try:main()
    except Exception as e:print('STOP: '+str(e),file=sys.stderr);sys.exit(1)
