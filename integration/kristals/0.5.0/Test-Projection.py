"""Non-destructive negative tests against shipped source; no runtime databases."""
from pathlib import Path
import argparse,copy,json,shutil,tempfile
from reader import BASE, load_collection, read,write,require,same

def test(framework,public):
    doc=load_collection(framework,public)
    require(len(doc['worlds'])==13 and doc['verified_knowledge_surfaces']==12,'counts')
    print('PASS native federation + 12 external surfaces')
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)/'collection';shutil.copytree(BASE/'collection',root)
        jsonp=root/'worlds/ksm-roadworks/canon/domain/scenario.json'
        save=jsonp.read_bytes();payload=json.loads(save);payload['editorial']['fr']['title']='uncommitted edit';write(jsonp,payload)
        try:load_collection(framework,public,root)
        except ValueError as exc:require('stale build' in str(exc),'unexpected refusal '+str(exc));print('PASS changed source refused')
        else:raise AssertionError('stale source accepted')
        jsonp.write_bytes(save)
        f=root/'worlds/ksm-roadworks/build/v9/state-snapshot.json';save=f.read_bytes();d=json.loads(save);d['scope']['world']='fakeplant';write(f,d)
        try:load_collection(framework,public,root)
        except ValueError:print('PASS cross-World state substitution refused')
        else:raise AssertionError('scope substitution accepted')
        f.write_bytes(save)
        rel=root/'release.json';save=rel.read_bytes();d=json.loads(save);d['root_commitment']['digest']='sha256:'+'0'*64;write(rel,d)
        try:load_collection(framework,public,root)
        except ValueError as exc:require('exact pin' in str(exc),'unexpected pin refusal');print('PASS root pin drift refused')
        else:raise AssertionError('root pin drift accepted')
        rel.write_bytes(save)
        with tempfile.TemporaryDirectory() as other:
            try:load_collection(framework,Path(other),root)
            except ValueError:print('PASS missing knowledge source refused')
            else:raise AssertionError('missing knowledge source accepted')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--framework',type=Path,required=True);p.add_argument('--knowledge-root',type=Path,required=True);a=p.parse_args();test(a.framework,a.knowledge_root)
