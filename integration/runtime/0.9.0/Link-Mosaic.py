"""Add only a small DEV-only link; never replace the dashboard or public pages."""
import argparse, pathlib, re, sys
p=argparse.ArgumentParser();p.add_argument('mosaic',type=pathlib.Path);a=p.parse_args()
page=a.mosaic/'src/pages/[lang]/worlds/index.astro'
if not page.is_file():sys.exit('STOP: current Worlds page absent; existing dashboard unchanged')
raw=page.read_bytes();s=raw.decode('utf-8-sig')
marker='KSM-LIVE-090'
if marker in s:
    if s.count(marker)!=1:sys.exit('STOP: ambiguous link')
    print('PASS Mosaic link already present');sys.exit(0)
# Only a new child of the existing BaseLayout, no replacement of content/styles.
matches=list(re.finditer(r'(?m)^[ \t]*<BaseLayout\b[^\r\n]*>[ \t]*(?=\r?$)',s))
if len(matches)!=1 or s.count('</BaseLayout>')!=1 or 'const locale' not in s:
    sys.exit('STOP: layout differs; no automatic modification. Dashboard is accessible directly.')
nl='\r\n' if b'\r\n' in raw else '\n'
link=nl+'  {import.meta.env.DEV && <div data-ksm-link="KSM-LIVE-090" style="max-width:1100px;margin:0 auto;padding:0.75rem 1rem;"><a href="http://127.0.0.1:4329/" target="_blank" rel="noopener noreferrer" style="color:inherit;text-decoration:underline;font-weight:600;">{locale === "fr" ? "Worlds en activité — console locale" : "Live Worlds — local console"}</a></div>}'
idx=matches[0].end()
# Preserve BOM and exact unrelated bytes.
new=(s[:idx]+link+s[idx:]).encode('utf-8')
if raw.startswith(b'\xef\xbb\xbf'):new=b'\xef\xbb\xbf'+new
need=page.with_name(page.name+'.ksm090.bak')
if need.exists() and need.read_bytes()!=raw:sys.exit('STOP: conflicting backup, no changes')
if not need.exists():need.write_bytes(raw)
tmp=page.with_name(page.name+'.ksm090.tmp');tmp.write_bytes(new);tmp.replace(page)
print('PASS DEV-only link; existing dashboard retained')
