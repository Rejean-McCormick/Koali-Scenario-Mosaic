"""Build all native projections, using the real product adapters. No DB or API."""
from pathlib import Path
import argparse, hashlib, json, os, subprocess, sys, tempfile
from reader import BASE, VERSION, load_collection, require, write, same, read

def execute(framework,knowledge,konnaxion,orgo,output,kx_adapter=None,orgo_adapter=None):
    output=output.resolve();require(not output.exists(),'projection output exists')
    output.parent.mkdir(parents=True,exist_ok=True)
    doc=load_collection(framework,knowledge)
    kx_adapter=kx_adapter or konnaxion/'backend/tools/project_kristal_mosaic.py'
    orgo_adapter=orgo_adapter or orgo/'tools/scenario-injector/project_kristal_mosaic.py'
    with tempfile.TemporaryDirectory(prefix='.ksm-project-',dir=output.parent) as t:
        stage=Path(t)/'projection';stage.mkdir()
        for script,host,target in [(kx_adapter,konnaxion,'Konnaxion_Worlds'),(orgo_adapter,orgo,'Orgo_Worlds')]:
            subprocess.run([sys.executable,str(script),'--integration',str(BASE),'--framework',str(framework),'--knowledge-root',str(knowledge),
                            '--host-root',str(host),'--output',str(stage/target)],check=True,env={**os.environ,'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8','PYTHONDONTWRITEBYTECODE':'1'})
        view=[r['world']['editorial'] for r in doc['worlds']]
        write(stage/'Mosaic/src/data/mosaic-worlds.v1.json',view)
        k=read(stage,'Konnaxion_Worlds/projection-receipt.json');o=read(stage,'Orgo_Worlds/projection-receipt.json')
        require(same(k['source_commitment'],doc['collection_commitment']) and same(o['source_commitment'],doc['collection_commitment']),'projection revision divergence')
        require(k['counts']['worlds']==o['counts']['worlds']==len(view),'world count')
        report={'format':'koali.ksm.projection-batch/1','version':VERSION,'source_commitment':doc['collection_commitment'],
                'konnaxion':k['counts'],'orgo':o['counts'],'mosaic_worlds':len(view),
                'verified_knowledge_surfaces':doc['verified_knowledge_surfaces'],'native_state_count':14,
                'knowledge_links':sum(len(r['knowledge']) for r in doc['worlds']),
                'runtime_writes':False,'publication':False}
        report['sha256']={p.relative_to(stage).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(stage.rglob('*')) if p.is_file()}
        write(stage/'batch-receipt.json',report)
        require(not output.exists(),'projection collision');os.rename(stage,output)
    print('PASS all three projections; '+str(output),flush=True);return report

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--framework',type=Path,required=True);p.add_argument('--knowledge-root',type=Path,required=True);p.add_argument('--konnaxion',type=Path,required=True);p.add_argument('--orgo',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();execute(a.framework.resolve(),a.knowledge_root.resolve(),a.konnaxion.resolve(),a.orgo.resolve(),a.output.resolve())
