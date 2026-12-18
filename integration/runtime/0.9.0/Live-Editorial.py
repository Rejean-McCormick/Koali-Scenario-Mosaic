"""Present current terminology with the unchanged 0.9 runtime and evidence locks.

Only the two scenario labels are projected. The native release, selectors,
checkpoints, task references, shared locking and API mutations remain owned by
Live.py. This is not a release migration.
"""
from pathlib import Path
import copy
import importlib.util
import json

HERE = Path(__file__).resolve().parent
PRESENTATION = HERE.parents[2] / 'src/data/mosaic-worlds.v1.json'
TARGETS = {'ksm-health-continuity', 'ksm-hospital-ops'}

def current_story(story, editorial):
    indexed = {x['world_key']: x for x in editorial}
    if len(indexed) != len(editorial) or [x['world_key'] for x in story] != [x['world_key'] for x in editorial]:
        raise ValueError('Editorial world keys/order differ from pinned runtime')
    result = copy.deepcopy(story)
    for world in result:
        key = world['world_key']
        if key not in TARGETS:
            continue
        item = indexed[key]
        if item['order'] != world['order']:
            raise ValueError('Editorial world order drift')
        for language in ('fr','en'):
            world[language]['title'] = item[language]['title']
        world['systems'] = list(item['systems'])
    return result

def load_live():
    spec = importlib.util.spec_from_file_location('ksm090_live_editorial', HERE / 'Live.py')
    live = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(live)
    live.STORY = current_story(live.STORY, json.loads(PRESENTATION.read_text(encoding='utf8')))
    return live

if __name__ == '__main__':
    try:
        load_live().main()
    except Exception as exc:
        raise SystemExit('STOP: '+str(exc)[:300])
