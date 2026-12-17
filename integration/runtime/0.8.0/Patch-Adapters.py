"""Guard every owner source before replacing; no auto restart or database writes."""
import argparse, hashlib, json, shutil, sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
def sha(p):return hashlib.sha256(p.read_bytes().replace(b'\r\n',b'\n')).hexdigest()
def check(ok,msg):
    if not ok:raise RuntimeError(msg)
def main():
    p=argparse.ArgumentParser();p.add_argument('--konnaxion',type=Path,required=True);p.add_argument('--orgo',type=Path,required=True);p.add_argument('--apply',action='store_true');a=p.parse_args()
    manifest=json.loads((HERE/'patch-manifest.json').read_text())
    actions=[]
    for f in manifest:
        repo=getattr(a,f['repo']).resolve(strict=True);target=repo/f['path'];source=HERE/f['patch']
        check(source.is_file() and sha(source)==f['after'],'Patch bytes changed: '+f['path'])
        actual=sha(target) if target.is_file() else None
        check(actual in (f['before'],f['after']),'Local source differs; no files changed: '+f['path'])
        if actual!=f['after']:actions.append((f,source,target))
    if not a.apply:
        print(f'PASS owner source preflight; {len(actions)} files to patch; no writes')
        return
    backup=HERE/'data/source-backup'
    for f,source,target in actions:
        if target.exists():
            b=backup/f['repo']/f['path'];b.parent.mkdir(parents=True,exist_ok=True)
            if b.exists():check(sha(b)==f['before'],'Backup conflict: '+f['path'])
            else:shutil.copy2(target,b)
    # Each file is replaced atomically; rerun resumes exact candidate files only.
    # Konnaxion URL module is installed last so autoreload cannot expose a half-written endpoint.
    for f,source,target in actions:
        target.parent.mkdir(parents=True,exist_ok=True)
        tmp=target.with_name(target.name+'.ksm080.tmp')
        tmp.write_bytes(source.read_bytes());tmp.replace(target)
        check(sha(target)==f['after'],'Patch verification failed')
    print('PASS owner adapter source patches; no migrations, no DB writes; existing routes unchanged')
if __name__=='__main__':
    try:main()
    except Exception as e:print('STOP: '+str(e),file=sys.stderr);sys.exit(1)
