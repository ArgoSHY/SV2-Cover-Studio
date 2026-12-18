"""Capture rendered pitch without modifying the active project."""
from pathlib import Path
import subprocess,json,sys

def query(action,**args):
    raw=subprocess.check_output(['node',str(Path(__file__).with_name('bridge.mjs')),'sv_query','-'],input=json.dumps(dict(action=action,args=args,dense='never')).encode())
    return json.loads(raw.decode().splitlines()[-1])

def capture(job):
    source=job/'04_sv2/HALO_06.svp'
    for group,start,count in [(2,0,4300),(3,43,3500),(4,85,900)]:
        dest=job/'03_analysis'/f'curve6_{group}.json'
        if dest.exists():continue
        if Path(query('get_project_info')['fileName']).resolve()!=source.resolve():
            raise RuntimeError('Select the intended source project in the bridge')
        data=query('get_computed_group_data',trackIndex=1,groupIndex=group,limit=120,
                   includeAttributes=False,pitchSample=dict(absoluteStart=start*1411200000,interval=14112000,frames=count))
        p=data['pitchSample']
        if p['pending'] or len(p['values'])!=count:raise RuntimeError('Pitch unavailable')
        with dest.open('x') as f:
            json.dump([None,[round(x*100) for x in p['values']]],f)

if __name__=='__main__':capture(Path(sys.argv[1]))
