import sys,json,uuid,copy
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    import workflow
    workflow.guard_experiment(Path(__file__), sys.argv[1:])

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.local/pkgs'))
import numpy as np
U=1411200000
def uid():return str(uuid.uuid4())

def create(job):
    base=job/'04_sv2'
    cfg=json.loads((base/'V9.json').read_text(encoding='utf-8-sig'))
    d=json.loads((base/'HALO_V8.svp').read_bytes().rstrip(bytes(1)))
    lead=d['tracks'][0]
    air=copy.deepcopy(lead)
    air.update(name='Breath',dispOrder=3)
    air['mainRef']['uuid']=uid()
    air['mainRef']['groupID']=air['mainGroup']['uuid']=uid()
    for ref,group in zip(air['groups'],list(d['library'][:3])):
        g=copy.deepcopy(group)
        ref['uuid']=uid()
        ref['groupID']=g['uuid']=uid()
        g['name']='Breath '+g['name']
        g['pitchControls']=[]
        for p in g['parameters'].values():p['points']=[]
        g['notes']=[]
        for start,end,db in cfg['breaths']:
            if ref['blickOffset']<=start*U<ref['blickAbsoluteEnd']:
                n=copy.deepcopy(group['notes'][0])
                n.update(uuid=uuid.uuid4().hex[:16],lyrics='br',phonemes='',pitch=60,onset=round(start*U)-ref['blickOffset'],duration=round((end-start)*U))
                n['takes']={'activeTakeId':0,'takes':[dict(id=0,seedDuration=0,seedPitch=0,seedTimbre=len(g['notes']),liked=False)]}
                g['notes'].append(n)
        print(g['name'],len(g['notes']))
        d['library'].append(g)
    for t in d['tracks'][3:]:t['dispOrder']+=1
    d['tracks'].insert(3,air)
    for i,(ref,g) in enumerate(zip(lead['groups'],d['library'][:3])):
        modes=ref['voice']['vocalModeParams']
        if i!=1:
            modes['Soft'].update(timbre=80 if not i else 86,pronunciation=36,pitch=7)
            modes['Whisper']=dict(timbre=11 if not i else 15,pronunciation=5,pitch=0)
        else:
            modes['Pop_ex']['timbre']=29
            modes['Soft']=dict(timbre=12,pronunciation=7,pitch=0)
        for name in ('tension','breathiness','loudness','pitchDelta'):
            curve=g['parameters'][name]
            x,y=curve['points'][::2],curve['points'][1::2]
            if not x:continue
            ticks=np.arange(min(x),max(x),U//100)
            v=np.interp(ticks,x,y)
            width=11 if name=='pitchDelta' else 29
            smooth=np.convolve(np.pad(v,width//2,mode='edge'),np.hanning(width)/np.hanning(width).sum(),'valid')
            scale=.22 if name=='pitchDelta' else .76
            vals=v*(1-scale)+smooth*scale
            if name=='breathiness':vals+=.035 if i==1 else .085
            if name=='tension':vals-=.02 if i==1 else .055
            curve['points']=[v for pair in zip(x,np.interp(x,ticks,vals).round(5).tolist()) for v in pair]
        for idx,extra in cfg['extend'][i]:
            n=g['notes'][idx-1]
            n['duration']+=round(extra*U)
            assert n['onset']+n['duration']<=g['notes'][idx]['onset']
    dest=job/'05_render/V9'
    dest.mkdir(exist_ok=True)
    d['uuid']=uid()
    d['renderConfig'].update(destination=str(dest.resolve()),filename='V9')
    with (base/'HALO_V9_Air.svp').open('xb') as f:f.write(json.dumps(d,ensure_ascii=False).encode()+bytes(1))
if __name__=='__main__':create(Path(sys.argv[1]))
