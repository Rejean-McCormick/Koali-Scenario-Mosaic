"""Activation of exactly 13 private KSM Worlds. Never resets or starts a service."""
import argparse, os, sys, subprocess, time, datetime, uuid, html, shutil, re
from pathlib import Path
from contract import *
HERE=Path(__file__).resolve().parent
MOSAIC=HERE.parents[2]
DATA=HERE/'data'
def log(s): print(s,flush=True)
def run(args,cwd=None,*,capture=False,input=None,env=None):
    r=subprocess.run([str(x) for x in args],cwd=cwd,encoding='utf-8',errors='replace',input=input,capture_output=capture,env=env)
    if r.returncode:
        if capture: print(r.stderr[-4000:],file=sys.stderr)
        raise RuntimeError(f'Command failed ({r.returncode}): {Path(str(args[0])).name} {str(args[1])[:80]}')
    return r.stdout if capture else None
def marker(s):
    lines=[x[9:] for x in s.splitlines() if x.startswith('KSM_JSON ')]
    require(len(lines)==1,'Missing runtime inspection receipt')
    return json.loads(lines[0])
def timestamp():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def url(port):return f'http://127.0.0.1:{port}'
def render(plans,journal,apiport,webport,kxport,kxrows):
    dst=DATA/'public-local';dst.mkdir(parents=True,exist_ok=True)
    e=html.escape
    def page(title,body):
        return '<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>'+e(title)+'</title><style>body{font:16px system-ui;background:#101b28;color:#f3f6fa;max-width:1100px;padding:28px;margin:auto}a{color:#8bd1ff}h1{font-size:2rem}article{padding:18px;border:1px solid #43566a;border-radius:12px;background:#182739}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(280px,1fr));gap:12px}small{color:#bacbd9}li{margin:7px 0}.links{display:flex;gap:20px;flex-wrap:wrap}</style><body>'+body+'</body></html>'
    cards=[]
    for p in plans:
        k=p['key'];r=read(DATA/'receipts'/f'{k}.json');n=sum(len(x['tasks']) for x in r['checkpoints'].values())
        topicids=next(x['content']['topics'] for x in kxrows if x['key']==k)
        title=e(p['title']);kx=f'{url(kxport)}/u/{UNIVERSE}/w/{k}/ethikos/deliberate/elite';orgo=url(webport)
        cards.append(f'<article><h2><a href="{k}.html">{title}</a></h2><p>{len(r["checkpoints"])} dossiers · {n} tâches de revue</p><div class="links"><a href="{kx}" target="_blank" rel="noopener">Konnaxion</a><a href="{orgo}/cases" target="_blank" rel="noopener">Orgo</a></div></article>')
        rows=[]
        for cp in p['checkpoints']:
            x=r['checkpoints'][cp['checkpoint']]
            topic_url=kx.rsplit('/',1)[0]+'/'+str(topicids[cp['topic']])+'?sidebar=ethikos'
            ts=''.join(f'<li>{e(t["title"])} — {e(t["status"])}</li>' for t in x['tasks'])
            rows.append(f'<article><h2>{e(cp["title"])}</h2><p>Signal traité · dossier {e(x["case_status"])}</p><a href="{orgo}/cases/{e(x["case_id"])}" target="_blank" rel="noopener">Ouvrir ce dossier dans Orgo</a> · <a href="{topic_url}" target="_blank" rel="noopener">Discussion Konnaxion</a><ul>{ts}</ul><small>Topic : {e(cp["topic"])}</small></article>')
        body=f'<a href="index.html">← Les 13 Worlds</a><h1>{title}</h1><p>Simulation privée · {len(rows)} dossiers · {n} tâches de revue.</p><p>Organisation Orgo : <code>{e(p["slug"])}</code> · compte <code>{EMAIL}</code>. Se connecter à cette organisation dans Orgo; aucun compte réel n’est assigné.</p><p><a href="{kx}" target="_blank" rel="noopener">Ouvrir le World Konnaxion</a></p><section>{"".join(rows)}</section><p><small>État constaté lors de la lecture native : {e(r["verified_at"])}. Pour les états actuels, ouvrir Orgo.</small></p>'
        (dst/f'{k}.html').write_text(page(p['title'],body),encoding='utf-8')
    (dst/'index.html').write_text(page('Koali — Worlds actifs',f'<h1>Koali Scenario Mosaic — 13 Worlds</h1><p>13 releases privées Konnaxion · 70 dossiers Orgo · 153 tâches de revue. Lecture native vérifiée le {e(journal["completed_at"])}.</p><p>Simulation uniquement. Aucune validation institutionnelle ni exécution extérieure. États à jour dans les applications natives.</p><section>{"".join(cards)}</section><p><small>Kristal {ROOT}</small></p>'),encoding='utf-8')
def main():
    p=argparse.ArgumentParser();p.add_argument('--mosaic',type=Path,default=MOSAIC);p.add_argument('--konnaxion',type=Path,required=True);p.add_argument('--konnaxion-worlds',type=Path,required=True);p.add_argument('--orgo',type=Path,required=True);p.add_argument('--orgo-worlds',type=Path,required=True);p.add_argument('--framework',type=Path,required=True);p.add_argument('--knowledge-root',type=Path,required=True);p.add_argument('--apply',action='store_true');p.add_argument('--kx-port',type=int,default=21130);p.add_argument('--workers',type=int,choices=[1,2],default=2);a=p.parse_args()
    for f in ['mosaic','konnaxion','konnaxion_worlds','orgo','orgo_worlds','framework','knowledge_root']:
        setattr(a,f,getattr(a,f).resolve(strict=True))
    require(HERE==a.mosaic/'integration/runtime/0.6.0','Run from installed Mosaic integration/runtime/0.6.0')
    require(1024<=a.kx_port<=65535,'Invalid Konnaxion port')
    DATA.mkdir(exist_ok=True)
    # Exclusive local lock; stale lock must be removed only after confirming no run exists.
    lock=DATA/'activation.lock'
    try: lock.mkdir()
    except FileExistsError: raise RuntimeError('Activation lock exists. Do not run two activations concurrently.')
    try: activate(a)
    finally: lock.rmdir()
def activate(a):
    source=a.mosaic/'integration/kristals/0.5.0'
    require(read(source/'collection/release.json')['root_commitment']['digest']==ROOT,'Wrong installed collection')
    backend=a.konnaxion/'backend'
    py=backend/'.venv/Scripts/python.exe'
    require(py.is_file(),'Native Konnaxion Python venv not found')
    lib=a.orgo/'tools/scenario-injector/lib.mjs'
    require(lib.is_file() and __import__('hashlib').sha256(lib.read_bytes().replace(b'\r\n',b'\n')).hexdigest()=='c244bc9b5709518f11756501ebad1795a06832c211389d7800934732cfdb7dfe','Native Orgo injector differs from qualified snapshot; review version first')
    # Re-read real Kristal artifacts and host adapters each run, never rewriting source catalogs.
    replay=DATA/('projection-'+uuid.uuid4().hex)
    log('1/5 — native Kristal reprojection / exact staged-byte comparison')
    env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONDONTWRITEBYTECODE':'1'}
    for name in ('KSM_PASSWORD','NODE_OPTIONS','NODE_PATH'):env.pop(name,None)
    run([sys.executable,source/'project_all.py','--framework',a.framework,'--knowledge-root',a.knowledge_root,'--konnaxion',a.konnaxion,'--orgo',a.orgo,'--output',replay],env=env)
    plans=validate_projection(replay,a.konnaxion_worlds,a.orgo_worlds)
    require(read(replay/'Mosaic/src/data/mosaic-worlds.v1.json')==read(a.mosaic/'src/data/mosaic-worlds.v1.json'),'Mosaic editorial data differs from Kristals')
    # Validate scope and actual native server roots before any runtime write.
    log('2/5 — native registry and existing Docker stack preflight')
    kxenv={**env,'KSM_KEYS':json.dumps(KEYS),'KSM_KX_WORLDS':str(a.konnaxion_worlds)}
    manage=[py,backend/'manage.py']
    def kx():
        cmd=f'exec(compile(open({str(HERE/"kx_inspect.py")!r}, encoding="utf-8").read(), "kx_inspect.py", "exec"))'
        return marker(run(manage+['shell','--settings=config.settings.local','-c',cmd],backend,capture=True,env=kxenv))
    compose=['docker','compose']
    def docker(args,**kw):return run(compose+args,a.orgo,env=env,**kw)
    running=set(docker(['ps','--services','--status','running'],capture=True).split())
    require({'api','worker','postgres','web'}<=running,'Start your existing Orgo stack normally first; this pack never starts/restarts services')
    def port(s,container):
        r=docker(['port',s,str(container)],capture=True).strip()
        m=re.fullmatch(r'127\.0\.0\.1:(\d+)',r);require(m,'Orgo must bind loopback only: '+s);return int(m[1])
    apiport=port('api',4000);webport=port('web',3000);base=url(apiport)+'/api/v3'
    # Only the reviewed native seed code may provision isolated tenants.
    seedhash=docker(['exec','-T','api','node','-e',"const f=require('fs'),c=require('crypto');console.log(c.createHash('sha256').update(f.readFileSync('apps/api/prisma/seed.ts','utf8').replace(/\\r\\n/g,'\\n')).digest('hex'))"],capture=True).strip()
    require(seedhash=='668190c5914507b0364f1723a7ded98d7546587b3c1497b7516040a63209614f','Running Docker seed code differs from qualified snapshot; stop')
    # Verify the API and worker in the same current Compose stack, no service startup.
    docker(['exec','-T','api','node','-e',"fetch('http://127.0.0.1:4000/health/ready').then(r=>{if(!r.ok)process.exit(1)}).catch(()=>process.exit(1))"])
    # KSM_HEALTH_FIX
    import http.client
    health = http.client.HTTPConnection("127.0.0.1", apiport, timeout=15)
    try:
        health.request("GET", "/health/ready")
        response = health.getresponse()
        require(response.status == 200, f"Orgo health HTTP {response.status}")
    finally:
        health.close()
    log("PASS Orgo API health")
    def orgos():
        return marker(docker(['exec','-T','api','node','-'],capture=True,input=(HERE/'orgo_inspect.cjs').read_text(encoding='utf-8')))['organizations']
    before=kx();ob=orgos()
    slugs={p['slug'] for p in plans}
    jpath=DATA/'journal.json'
    fingerprint={'kx_host':before['host'],'kx_db':before['db'],'roots':{k:str(getattr(a,k)) for k in ['mosaic','konnaxion','konnaxion_worlds','orgo','orgo_worlds']},'apiport':apiport,'webport':webport,'root':ROOT}
    if jpath.exists():
        j=read(jpath);require(j['fingerprint']==fingerprint,'Runtime target changed since first attempt')
        require(before['universe_id'] is None or j.get('kx_intent') is True,'Unknown target Universe')
        if j.get('universe_id'):require(j['universe_id']==before['universe_id'],'Target universe ID changed')
        require(all(x['slug'] in j['orgs'] and j['orgs'][x['slug']]==x['id'] for x in ob if x['slug'] in slugs),'Unknown/colliding Orgo organization. No overwrite/adoption.')
        require(all(any(x['slug']==k and x['id']==v for x in ob) for k,v in j['orgs'].items()),'Previously provisioned organization missing')
    else:
        require(before['universe_id'] is None and not before['target'],'Target Universe already exists without activation journal; refuse automatic adoption')
        require(not any(x['slug'] in slugs for x in ob),'Existing Orgo organization collision; refuse')
        j={'fingerprint':fingerprint,'orgs':{},'created_at':timestamp()}
    # Prevent partial generation from displaying a success page.
    if a.apply and (DATA/'public-local').exists():
        # Only remove our own generated console; do not expose stale successful states.
        shutil.rmtree(DATA/'public-local')
    if not a.apply:
        log('PLAN PASS — 13 Worlds / 70 checkpoints / 153 review tasks; no runtime writes. Rerun with --apply.')
        return
    password=os.environ.get('KSM_PASSWORD','')
    require(12<=len(password)<=200,'Set KSM_PASSWORD in this process (12–200 characters)')
    j['kx_intent']=True;write(jpath,j)
    write(DATA/'before.json',{'kx':before,'orgo':ob})
    def assert_kx(after):
        require(after['outside']==before['outside'] and after['other_universes']==before['other_universes'],'Non-target registry changed during activation; stop, inspect')
    def assert_orgo(after):
        require([x for x in after if x['slug'] not in slugs]==[x for x in ob if x['slug'] not in slugs],'Other Orgo organization registry changed; stop, inspect')
    def apply_kx(promote=False):
        args=manage+['worlds_apply_universe',UNIVERSE,'--pack-version',VERSION,'--local-workers',str(a.workers),'--storage-reserve-mib','32','--settings=config.settings.local']
        if promote:args+=['--promote']
        run(args,backend,env=env)
    log('3/5 — build native Konnaxion releases (no promotion yet; capacity guard enabled)')
    if not (len(before['target'])==13 and all(x['state'] in ('ready','current') for x in before['target'])):
        apply_kx()
    built=kx();assert_kx(built);require(len(built['target'])==13 and all(x['state'] in ('ready','current') for x in built['target']),'Not all 13 releases READY/CURRENT')
    j['universe_id']=built['universe_id'];write(jpath,j)
    log('4/5 — provision isolated Orgo tenants; inject and verify native workflow effects')
    (DATA/'receipts').mkdir(exist_ok=True);(DATA/'plans').mkdir(exist_ok=True)
    for i,plan in enumerate(plans,1):
        key=plan['key'];slug=plan['slug'];log(f'[{i}/13] {key}')
        existing=orgos();assert_orgo(existing)
        matching=[x for x in existing if x['slug']==slug]
        if slug not in j['orgs']:
            require(not matching,'Orgo slug collision: '+slug)
            # Only product-supported provisioning; secret travels in stdin, not CLI or receipts.
            docker(['exec','-T','api','node','-e',(HERE/'orgo_seed.cjs').read_text(encoding='utf-8')],input=json.dumps({'slug':slug,'email':EMAIL,'password':password}))
            after=orgos();assert_orgo(after);matching=[x for x in after if x['slug']==slug]
            require(len(matching)==1 and matching[0]['status']=='active','Tenant seed verification failed')
            j['orgs'][slug]=matching[0]['id'];write(jpath,j)
        require(len(matching)==1 and matching[0]['id']==j['orgs'][slug] and matching[0]['status']=='active','Wrong synthetic tenant')
        pp=DATA/'plans'/f'{key}.json';rp=DATA/'receipts'/f'{key}.json';write(pp,plan)
        # Login throttling: native API allows 10 attempts/min/IP.
        if i>1:time.sleep(7)
        run(['node',HERE/'orgo_apply.mjs',lib,pp,rp,base,j['orgs'][slug]],env={**env,'KSM_PASSWORD':password})
    assert_orgo(orgos())
    rec=[read(DATA/'receipts'/f'{p["key"]}.json') for p in plans]
    require(sum(len(r['checkpoints']) for r in rec)==70 and sum(len(c['tasks']) for r in rec for c in r['checkpoints'].values())==153 and all(r.get('verified_at') for r in rec),'Runtime receipt total mismatch')
    log('5/5 — promote only KSM, verify all 13 current and generate local console')
    validate_projection(replay,a.konnaxion_worlds,a.orgo_worlds)
    current=kx();assert_kx(current);require(len(current['target'])==13 and all(x['state'] in ('ready','current') for x in current['target']),'Target changed before final promotion')
    if not all(x['state']=='current' for x in current['target']):
        apply_kx(promote=True)
    end=kx();oe=orgos();assert_kx(end);assert_orgo(oe)
    require(len(end['target'])==13 and all(x['state']=='current' for x in end['target']),'Promotion incomplete')
    require(sum(len(x['content']['topics']) for x in end['target'])==70 and sum(x['content']['actors'] for x in end['target'])==58 and sum(x['content']['arguments'] for x in end['target'])==140 and sum(x['content']['sources'] for x in end['target'])==20,'Konnaxion content total mismatch')
    j['completed_at']=timestamp();write(jpath,j)
    write(DATA/'final-receipt.json',{'root':ROOT,'universe':UNIVERSE,'version':VERSION,'worlds':end['target'],'orgo_orgs':j['orgs'],'case_count':70,'task_count':153,'other_registry_unchanged':True,'completed_at':j['completed_at']})
    render(plans,j,apiport,webport,a.kx_port,end['target'])
    log('PASS: 13 private current Worlds; 70 processed checkpoints / 153 persisted synthetic tasks. Local console ready.')
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('STOP: '+str(e),file=sys.stderr,flush=True);sys.exit(1)
