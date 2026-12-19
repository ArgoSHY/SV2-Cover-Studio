"""Prepare a new HALO take from a local pitch comparison and a private score."""
import json,sys,uuid
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import workflow
    workflow.guard_experiment(Path(__file__), sys.argv[1:])

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.local/pkgs'))
import numpy as np

def prepare(job):
    base=job/'04_sv2'
    a=job/'03_analysis'
    data=json.loads((base/'HALO_06.svp').read_bytes().rstrip(b'\0'))
    spec=json.loads((base/'V7.json').read_text(encoding='utf-8-sig'))
    f,amp,c=np.loadtxt(a/'f0.csv',delimiter=',').T
    for i,(g,start) in enumerate(zip(data['library'],[0,4300,8500]),2):
        p=np.array(json.loads((a/f'curve6_{i}.json').read_text())[1])/100
        end=start+len(p)
        delta=(f[start:end]-p)*100
        valid=(p>32)&(abs(delta)<110)&(c[start:end]>.83)&(amp[start:end]>-34)
        corr=np.zeros(len(p))
        for k in range(4,len(p)-4):
            region=slice(k-4,k+5)
            r=delta[region][valid[region]]
            if valid[k] and len(r)>=7 and np.std(r)<23:
                corr[k]=np.clip(.44*np.median(r),-19,19)
        corr=np.convolve(corr,np.hanning(11)/5,'same')
        curve=g['parameters']['pitchDelta']
        x,y=curve['points'][::2],curve['points'][1::2]
        times=np.arange(len(p))*14112000
        grid=np.union1d(x,times[::3])
        grid=grid[(grid>=min(x))&(grid<=max(x))]
        z=np.interp(grid,x,y)+np.interp(grid,times,corr)
        curve['points']=[v for pair in zip(grid.tolist(),z.round(4).tolist()) for v in pair]
        print(g['name'],int((abs(corr)>4).sum()),'frames >4 cents')
    for g in data['library']:
        for idx,old,new in spec['diction'].get(g['name'],[]):
            note=g['notes'][idx-1]
            assert note['lyrics']==old
            note['lyrics']=new
    for t in data['tracks'][:3]:
        for ref in t['groups']:
            for mode,amount in spec['colors'].get(str(round(ref['blickOffset']/1411200000))+t['name'],{}).items():
                ref['voice']['vocalModeParams'][mode]['timbre']=amount
    dest=job/'05_render/V7'
    data['renderConfig'].update(destination=str(dest.resolve()),filename='V7')
    data['uuid']=str(uuid.uuid4())
    dest.mkdir(exist_ok=False)
    with (base/'HALO_07.svp').open('xb') as out:
        out.write(json.dumps(data,ensure_ascii=False).encode()+bytes(1))

if __name__=='__main__':
    prepare(Path(sys.argv[1]))
