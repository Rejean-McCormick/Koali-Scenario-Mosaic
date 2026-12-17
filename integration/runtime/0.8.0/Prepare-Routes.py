"""Create scoped route secrets from qualified 0.7 bindings; no runtime writes."""
import argparse, hashlib, json, os, secrets, sys, uuid
from pathlib import Path
HERE=Path(__file__).resolve().parent
PREV=HERE.parent/'0.7.0'
sys.path.insert(0,str(PREV))
from contract import KEYS, ROOT, UNIVERSE, require, read, write

def generate(bindings,final,old,port,existing=None):
    require(bindings['universe']==final['universe']==UNIVERSE and bindings['source']==final['root']==ROOT,'Wrong KSM source')
    rows=bindings['worlds']; require([w['key'] for w in rows]==KEYS,'World list mismatch')
    releases={w['key']:w for w in final['worlds']}; orgs=final['orgo_orgs']
    if existing:
        require(existing['universe']==UNIVERSE and len(existing['routes'])==13,'Existing registry differs')
        prior={r['world_key']:r for r in existing['routes']}
    else:prior={}
    routes=[]; seen=set(); cases=set()
    for w in rows:
        k=w['key']; org=w['organization_id']; release=releases[k]
        require(w['workflow']['state']=='verified' and org==orgs[k+'-050'] and w['slug']==k+'-050','Unverified tenant')
        require(all(w[f]==release[g] for f,g in [('world_id','id'),('release_id','release_id'),('release','release'),('checksum','checksum')]) and release['state']=='current','Release changed')
        require(str(uuid.UUID(org))==org,'Invalid org UUID')
        receipt=read(old/'receipts'/f'{k}.json')
        require(receipt['organization_id']==org and receipt['world']==k,'Wrong original receipt')
        tasks={}
        for c in w['checkpoints']:
            rc=receipt['checkpoints'][c['checkpoint']]
            require(c['case_id']==rc['case_id'] and c['signal_id']==rc['signal_id'] and c['topic_id']==release['content']['topics'][c['topic']],'Checkpoint linkage changed')
            require(c['case_id'] not in cases,'Duplicate case');cases.add(c['case_id'])
            require({t['id']:t['step'] for t in c['tasks']}=={t['id']:t['step'] for t in rc['tasks']},'Task receipt changed')
            for t in c['tasks']:
                tid=t['id'];require(str(uuid.UUID(tid))==tid and tid not in seen,'Duplicate/invalid task');seen.add(tid)
                tasks[tid]={'case_id':c['case_id'],'topic_id':str(c['topic_id']),'checkpoint':c['checkpoint'],'step_ref':t['step']}
        route={'world_key':k,'organization_id':org,'slug':w['slug'],'world_id':w['world_id'],'release_id':w['release_id'],'release':w['release'],'checksum':w['checksum'],'tasks':tasks,'endpoint':f'http://host.docker.internal:{port}/api/integrations/ik/konnaxion/ksm-return/'}
        if prior:
            prior_route=prior[k]
            require({x:y for x,y in prior_route.items() if x!='token'}==route,'Registry binding/port changed. No automatic route replacement.')
            token=prior_route['token']
        else:token=secrets.token_hex(32)
        route['token']=token;routes.append(route)
    require(len(cases)==70 and len(seen)==153 and len({r['organization_id'] for r in routes})==13 and len({r['token'] for r in routes})==13,'Route counts differ')
    orgo={'universe':UNIVERSE,'routes':routes}
    kx={'universe':UNIVERSE,'routes':[{**{k:v for k,v in r.items() if k not in ('token','endpoint')},'token_sha256':hashlib.sha256(r['token'].encode()).hexdigest()} for r in routes]}
    return orgo,kx

def main():
    p=argparse.ArgumentParser();p.add_argument('--directory',type=Path,required=True);p.add_argument('--port',type=int,default=21131);a=p.parse_args()
    require(1024<=a.port<=65535,'Invalid Konnaxion local API port')
    old=HERE.parent/'0.6.0'/'data'; directory=a.directory
    existing=read(directory/'orgo-routes.json') if (directory/'orgo-routes.json').exists() else None
    orgo,kx=generate(read(PREV/'data/bindings.json'),read(old/'final-receipt.json'),old,a.port,existing)
    kxp=directory/'routes.json'; op=directory/'orgo-routes.json'
    require(not kxp.exists() or read(kxp)==kx,'Konnaxion route registry conflict')
    if not op.exists():write(op,orgo)
    if not kxp.exists():write(kxp,kx)
    # Only worker receives its own scoped credentials via a read-only bind.
    overlay={'services':{'worker':{'environment':{'KSM_IK_ROUTES_FILE':'/run/koali-ksm/routes.json'},
           'volumes':[{'type':'bind','source':str(op.resolve()),'target':'/run/koali-ksm/routes.json','read_only':True}]}}}
    write(directory/'worker.compose.json',overlay)
    print('PASS 13 routes / 70 cases / 153 task scopes; secrets local only; no runtime writes')
if __name__=='__main__':
    try:main()
    except Exception as exc:print('STOP: '+str(exc),file=sys.stderr);sys.exit(1)
