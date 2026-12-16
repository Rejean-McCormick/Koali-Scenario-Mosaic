"""Generate the current bilingual offline catalogue from the same JSON as Astro."""
from html import escape as e
import json

def write_worlds(root, preview):
    worlds=json.loads((root/'src/data/mosaic-worlds.v1.json').read_text(encoding='utf8'))
    for lang in ('fr','en'):
        fr=lang=='fr'; alt='en' if fr else 'fr'; title='13 mondes à découvrir' if fr else '13 worlds to discover'
        note='Scénarios de simulation — packs natifs candidats, accès runtime non qualifié.' if fr else 'Simulation scenarios — native candidate packs, runtime access not qualified.'
        archive='Archives — 36 scénarios historiques' if fr else 'Archive — 36 historical scenarios'
        back='Retour aux 13 Worlds' if fr else 'Back to the 13 Worlds'
        def page(heading,body,detail=None):
            prefix='../../' if detail else './'; assets='../../../assets/' if detail else '../assets/'
            alt_href=f'../../../{alt}/worlds/{detail}/index.html' if detail else f'../{alt}/index.html'
            return f'<!doctype html><html lang="{lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{e(heading)} | Koali</title><link rel="stylesheet" href="{assets}styles.css"><style>.worlds{{max-width:1100px;margin:auto;padding:2rem 1rem;line-height:1.6}}.tiles{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:1rem}}.tile{{display:flex;flex-direction:column;align-items:center;justify-content:center;min-height:140px;border:1px solid #397f79;border-radius:12px;text-decoration:none;text-align:center;padding:1rem}}.tile:focus-visible,.tile:hover{{outline:2px solid #69b7ae}}.num{{background:#1e6864;color:white;clip-path:polygon(50% 0,100% 25%,100% 75%,50% 100%,0 75%,0 25%);padding:1rem;margin-bottom:.6rem}}</style></head><body><header class="site-header"><a class="brand" href="{prefix}index.html"><strong>Koali Scenario Mosaic</strong></a><nav class="language-switcher"><a href="{prefix}archive.html">{e(archive)}</a><a href="{prefix}architecture/index.html">Architecture</a><a href="{alt_href}" lang="{alt}">{alt.upper()}</a></nav></header><main class="worlds"><h1>{e(heading)}</h1>{body}</main></body></html>'
        cards=[]
        for w in worlds:
            k=w['world_key']; loc=w[lang]; label=f'{w["order"]:02d}'
            cards.append(f'<a class="tile" href="worlds/{k}/index.html"><span class="num">{label}</span><strong>{e(loc["title"])}</strong></a>')
            out=preview/lang/'worlds'/k/'index.html';out.parent.mkdir(parents=True,exist_ok=True)
            out.write_text(page(loc['title'],f'<p><a href="../../index.html">← {e(back)}</a></p><p>{e(loc["story"])}</p><p>{e(" · ".join(w["systems"]))}</p><p class="archive-notice">{e(note)}</p>',k),encoding='utf8')
        (preview/lang/'index.html').write_text(page(title,f'<p>{e(note)}</p><p><a href="archive.html">{e(archive)}</a></p><div class="tiles">{"".join(cards)}</div>'),encoding='utf8')
