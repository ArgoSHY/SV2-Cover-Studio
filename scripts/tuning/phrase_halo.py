"""Apply a local phrase score to a HALO arrangement at 120 bpm."""
import json, sys, uuid
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import workflow
    workflow.guard_experiment(Path(__file__), sys.argv[1:])

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.local/pkgs'))
import numpy as np

def arrange(job, tag):
    base = job/'04_sv2'
    score = json.loads((base/(tag+'.json')).read_text(encoding='utf-8-sig'))
    data = json.loads((base/score['source']).read_bytes().rstrip(b'\0'))
    assert [len(g['notes']) for g in data['library']] == score['counts']
    assert all(t['bpm']==120 for t in data['time']['tempo'])
    for group in data['library']:
        offset = score['offset'][group['name']]
        scale = .65 if group['name'].startswith('Double') else 1
        times, *curves = np.array(score['phrases'],float).T
        for name, values in zip(['loudness','tension','breathiness','vibratoEnv','pitchDelta'],curves):
            p = group['parameters'][name]
            x,y = p['points'][::2],p['points'][1::2]
            ticks = np.rint((times-offset)*1411200000).astype('int64')
            grid = np.union1d(x,ticks[(ticks>=min(x)) & (ticks<=max(x))])
            result = np.interp(grid,x,y)+scale*np.interp(grid,ticks,values)
            if name in ('tension','breathiness'):
                result = np.clip(result,-1,1)
            p['points'] = [v for pair in zip(grid.tolist(),result.round(5).tolist()) for v in pair]
    dest = job/'05_render'/tag
    data['uuid'] = str(uuid.uuid4())
    data['renderConfig'].update(destination=str(dest.resolve()),filename=tag)
    dest.mkdir(parents=True,exist_ok=False)
    with (base/score['output']).open('xb') as f:
        f.write(json.dumps(data,ensure_ascii=False).encode()+b'\0')

if __name__=='__main__':
    arrange(Path(sys.argv[1]),sys.argv[2])
