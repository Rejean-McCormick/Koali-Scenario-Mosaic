import importlib.util, pathlib, sys, threading, time, http.client, socket, json, webbrowser
p=pathlib.Path(__file__).resolve().with_name('Live.py')
spec=importlib.util.spec_from_file_location('live_test',p)
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
# Avoid access to native systems: only the deterministic offline fixture.
test_spec=importlib.util.spec_from_file_location('test_fixture',p.with_name('Test-Live.py'))
tm=importlib.util.module_from_spec(test_spec);test_spec.loader.exec_module(tm)
reg,b,raw=tm.fixture()
worlds=m.validate_registry(reg,b)
rows=[m.reconcile(*worlds[k],*raw[k]) for k in m.KEYS]
d={'phase':'ready','captured_at':'2026-01-01T00:00:03Z','progress':'','worlds':rows,'totals':m.summarize(rows)}
m.observe=lambda *a,**kw:d['worlds']
m.serve.__globals__['local_gate']=__import__('contextlib').nullcontext
webbrowser.open=lambda *_:None
with socket.socket() as s:
 s.bind(('127.0.0.1',0));m.PORT=s.getsockname()[1]
threading.Thread(target=m.serve,args=(None,),daemon=True).start()
def req(method,path,headers=None):
 c=http.client.HTTPConnection('127.0.0.1',m.PORT,timeout=2)
 try:
  c.request(method,path,headers=headers or {});r=c.getresponse();return r.status,r.read(),dict(r.getheaders())
 finally:c.close()
for i in range(20):
 try:
  code,body,headers=req('GET','/state');break
 except OSError:time.sleep(.05)
assert code==200 and json.loads(body)['totals']['verified_events']==54
assert headers['Cache-Control']=='no-store' and 'frame-ancestors' in headers['Content-Security-Policy']
assert req('GET','/')[0]==200
assert req('GET','/app.js')[0]==200
assert req('GET','/style.css')[0]==200
assert req('GET','/../Live.py')[0]==404
assert req('GET','/state',{'Host':'bad.example'})[0]==403
assert req('GET','/state',{'Sec-Fetch-Site':'cross-site'})[0]==403
assert req('POST','/state')[0]==405
assert req('PATCH','/state')[0]==405
print('PASS HTTP local mock: 4 GET assets/data; denied traversal, foreign Host, cross-site read, POST/PATCH; no-store + CSP')
