import sys, pathlib; sys.path.insert(0,str(pathlib.Path(__file__).resolve().parent))
from prepare_import import call, prepare, Path, json
import sys
job=Path(sys.argv[1])
info=call('sv_query',dict(action='get_project_info'))
if (info['trackCount']!=1 or info['durationBlicks'] or info['tempoAtStart']['bpm']!=120 or info['playback']['status']!='stopped' or info['fileName']):
    raise SystemExit('Expected unsaved empty stopped 120 BPM project')
plan=prepare(job)
if len(plan['sourceTempo'])!=1 or plan['sourceTempo'][0]['bpm']!=120:
    raise SystemExit('Expected constant 120 BPM draft')
notes=json.loads((job/'03_analysis/notes_draft.json').read_text())['notes']
if len(notes)!=plan['lane']['noteCount'] or not 0<len(notes)<=512:
    raise SystemExit('Check notes')
q=dict(action='get_track_notes',args=dict(trackIndex=1))
before=call('sv_query',dict(**q,contextMode='writeIntent'))
g,=before['groups']
if g['instrumental'] or not g['main'] or before['track']['noteCount'] or g['timeOffset']:
    raise SystemExit('Expected empty vocal track')
unit=info['quarterBlicks']//50
args=dict(trackIndex=1,groupIndex=1,groupUuid=info['currentEditor']['group']['groupUuid'],
    notes=[dict(onset=a*unit,duration=(b-a)*unit,pitch=p,lyrics='ら') for a,b,p in notes],
    grouping='ensureNonMain',groupName='Melody draft')
result=call('draft',args)
print(str(result)[:350])
print(call('sv_query',q)['track'])
