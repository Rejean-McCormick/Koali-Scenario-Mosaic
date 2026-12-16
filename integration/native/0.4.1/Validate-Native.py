"""Validate against the actual host snapshot validators, without DB/API access."""
from pathlib import Path
import argparse, hashlib, importlib.util, json, subprocess
P=Path(__file__).resolve().parent
p=argparse.ArgumentParser(); p.add_argument('--konnaxion',required=True,type=Path); p.add_argument('--orgo',required=True,type=Path); a=p.parse_args()
manifest=json.loads((P/'SHA256.json').read_text(encoding='utf-8'))
for rel,digest in manifest.items():
    f=P/rel
    if not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest()!=digest: raise SystemExit('SHA256 mismatch: '+rel)
print('SHA256 OK',flush=True)
f=a.konnaxion/'backend/konnaxion/ethikos/demo_import/schema.py'
spec=importlib.util.spec_from_file_location('host_schema',f); mod=importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
cli=a.orgo/'tools/scenario-injector/cli.mjs'
q=json.loads((P/'qualification.json').read_text(encoding='utf-8'))
for row in q['worlds']:
    k=row['world']; seed=P/'Konnaxion_Worlds/universes/koali-scenario-mosaic/worlds'/k/'scenarios/mosaic.json'; data=json.loads(seed.read_text(encoding='utf-8'))
    errors=mod.validate_demo_scenario(data)
    if errors: raise SystemExit(f'{k}: {errors}')
    root=P/'Orgo_Worlds/world-packs'/k; pack=json.loads((root/'world-pack.json').read_text(encoding='utf-8'))
    for cp in pack['checkpoint_order']:
        f=root/pack['checkpoints'][cp]['scenario']
        for cmd in ('validate','plan'):
            result=subprocess.run(['node',str(cli),cmd,str(f)],capture_output=True,encoding='utf-8',errors='replace')
            if result.returncode: raise SystemExit(f'{k}/{cp} {cmd}: {result.stdout}\n{result.stderr}')
    print(f'PASS {k}: ethiKos v3; {len(pack["checkpoint_order"])} Orgo checkpoints validate/plan',flush=True)
print('PASS 13 Worlds. No DB or API calls; no injection.',flush=True)
