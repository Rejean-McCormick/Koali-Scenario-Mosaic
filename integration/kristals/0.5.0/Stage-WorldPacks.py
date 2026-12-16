"""Explicit addition to owner *source* catalogs; no running Universe or release changes."""
from pathlib import Path
import argparse, hashlib,json,shutil,sys
from reader import BASE, VERSION, UNIVERSE, PROFILES, require, read, same
def stage(generated,kxworlds,orgoworlds):
    report=read(generated,'batch-receipt.json')
    release=read(BASE/'collection','release.json')
    require(report['version']==VERSION and same(report['source_commitment'],release['root_commitment']) and report['runtime_writes'] is False,'wrong projection receipt')
    actual={p.relative_to(generated).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in generated.rglob('*') if p.is_file() and p.name!='batch-receipt.json'}
    require(actual==report['sha256'],'projection bytes changed; regenerate')
    sources=[(generated/'Konnaxion_Worlds/universes'/UNIVERSE,kxworlds/'universes'/UNIVERSE)]
    sources.extend((generated/'Orgo_Worlds/world-packs'/k,orgoworlds/'world-packs'/k) for k in PROFILES)
    for src,dest in sources:
        require(src.is_dir() and dest.parent.is_dir() and not dest.exists(),'source missing or destination already exists: '+str(dest))
    made=[]
    try:
        for src,dest in sources:
            dest.mkdir();made.append(dest)
            shutil.copytree(src,dest,dirs_exist_ok=True)
        print('STAGED 1 private Konnaxion Universe + 13 Orgo World source packs; no runtime apply.')
    except BaseException:
        for dest in reversed(made):shutil.rmtree(dest)
        raise
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--generated',type=Path,default=BASE/'generated');p.add_argument('--konnaxion-worlds',type=Path,required=True);p.add_argument('--orgo-worlds',type=Path,required=True);a=p.parse_args();stage(a.generated.resolve(),a.konnaxion_worlds.resolve(),a.orgo_worlds.resolve())
