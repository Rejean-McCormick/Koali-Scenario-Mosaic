"""Offline 13-World dashboard: same renderer and interaction engine as Astro."""
from html import escape as e
import json
import shutil
import subprocess

def node(root, program, *args):
    return subprocess.run(['node','--input-type=module','-e',program,*args],
                          cwd=root,check=True,capture_output=True,encoding='utf8').stdout

def write_worlds(root, preview):
    worlds=json.loads((root/'src/data/mosaic-worlds.v1.json').read_text(encoding='utf8'))
    shutil.copy2(root/'src/styles/world-mosaic.css',preview/'assets/world-mosaic.css')
    if (root/'public/worlds').is_dir():
        shutil.copytree(root/'public/worlds',preview/'assets/worlds',dirs_exist_ok=True)
    # No separate interaction implementation for the active catalogue.
    compiled=node(root,r'''
import {stripTypeScriptTypes} from 'node:module';
import {readFileSync} from 'node:fs';
const ts=readFileSync('src/scripts/mosaic.ts','utf8');
process.stdout.write(stripTypeScriptTypes(ts).replace(/export\s*\{\s*\}\s*;?\s*$/,''));
''')
    (preview/'assets/world-app.js').write_text(compiled,encoding='utf8')
    for lang in ('fr','en'):
        fr=lang=='fr'; alt='en' if fr else 'fr'; title='Mosaïque de scénarios Koali' if fr else 'Koali Scenario Mosaic'
        note='Scénarios de simulation — accès runtime non qualifié.' if fr else 'Simulation scenarios — runtime access not qualified.'
        archive='Archives' if fr else 'Archive'
        back='Retour à la mosaïque' if fr else 'Back to the Mosaic'
        def page(heading,body,detail=None):
            prefix='../../' if detail else './'; assets='../../../assets/' if detail else '../assets/'
            alt_href=f'../../../{alt}/worlds/{detail}/index.html' if detail else f'../{alt}/index.html'
            scripts='' if detail else f'<script src="{assets}world-app.js"></script><script src="{assets}preview-layout.js"></script>'
            return f'''<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(heading)} | Koali</title><link rel="stylesheet" href="{assets}styles.css"><link rel="stylesheet" href="{assets}world-mosaic.css"></head>
<body><header class="site-header"><a class="brand" href="{prefix}index.html"><img class="brand-mark" src="{assets}brand/koali-mark.svg" alt=""><span class="brand-copy"><span class="brand-product"><strong>Koali</strong><span>{e(title)}</span></span><small>the Sociotechnical Operating System</small></span></a><nav class="language-switcher"><a class="architecture-nav-link" href="{prefix}index.html">13 {'mondes' if fr else 'worlds'}</a><a class="architecture-nav-link" href="{prefix}archive.html">{e(archive)}</a><a class="architecture-nav-link" href="{prefix}architecture/index.html">Architecture</a><a class="active" href="{alt_href}" lang="{alt}">{alt.upper()}</a></nav></header><main>{body}</main>{scripts}</body></html>'''
        for w in worlds:
            k=w['world_key']; loc=w[lang]
            out=preview/lang/'worlds'/k/'index.html';out.parent.mkdir(parents=True,exist_ok=True)
            out.write_text(page(loc['title'],f'<article class="world-detail"><p><a href="../../index.html#{e(k)}">← {e(back)}</a></p><h1>{e(loc["title"])}</h1><p>{e(loc["story"])}</p><p>{e(" · ".join(w["systems"]))}</p><p class="archive-notice">{e(note)}</p></article>',k),encoding='utf8')
        dashboard=node(root,'''
import {renderWorldMosaic} from './src/lib/world-mosaic.mjs';
process.stdout.write(renderWorldMosaic(process.argv[1],{assetPrefix:'../assets/',detailPrefix:'./worlds/'}));
''',lang)
        (preview/lang/'index.html').write_text(page(title,dashboard),encoding='utf8')
