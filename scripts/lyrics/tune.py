if __name__ == "__main__":
    raise SystemExit("Historical experiment only. Use cover.py next JOB for the managed workflow.")
import sys, wave, json, uuid, re, copy, csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.local/pkgs'))
import numpy as np

def analyze(job):
    with wave.open(str(job/'02_stems/reference.wav')) as f:
        assert f.getparams()[:3]==(2,2,44100)
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).mean(1)/32768
    x=np.pad(x,1323)
    result=[]
    win=np.hanning(2646)
    for i in range(0,len(x)-2646,441):
        frame=x[i:i+2646]
        amp=10*np.log10(np.mean(frame[882:1764]**2)+1e-12)
        y=frame*win
        ac=np.fft.irfft(abs(np.fft.rfft(y,8192))**2)[:501]
        ac/=ac[0]+1e-12
        p=np.flatnonzero((ac[1:-1]>ac[:-2])&(ac[1:-1]>=ac[2:]))+1
        p=p[(p>=49)&(ac[p]>.43)]
        midi=conf=0
        if len(p) and amp>-37:
            k=p[np.argmax(ac[p]*np.exp(-p/1200))]
            conf=ac[k]
            lag=k+.5*(ac[k-1]-ac[k+1])/(ac[k-1]-2*ac[k]+ac[k+1])
            midi=69+12*np.log2(44100/lag/440)
        result.append((midi,amp,conf))
    np.savetxt(job/'03_analysis/f0.csv',result,delimiter=',',fmt='%.4f',header='midi,rms_db,periodicity (10ms)')
if __name__=='__main__':analyze(Path(sys.argv[1]))

def express(data,job):
    f0,level,confidence=np.loadtxt(job/'03_analysis/f0.csv',delimiter=',').T
    group=data['library'][0]
    notes=group['notes']
    group['name']='Japanese - vocal phrasing'
    unit=14112000
    curves={key:{} for key in ['pitchDelta','loudness','breathiness']}
    pitch,volume,air=curves.values()
    last=0
    for idx,n in enumerate(notes):
        a=n['onset']//unit
        b=a+n['duration']//unit
        if a-last>=6:
            for curve in curves.values():
                curve[last+2]=curve[a-2]=0
        for i in range(a,b,3):
            block=slice(max(i-3,0),i+4)
            offset=f0[block]-n['pitch']
            ok=(confidence[block]>.57)&(abs(offset)<1.65)
            edge=min(1,(i-a+1)/6,(b-i)/6)
            delta=np.median(offset[ok]) if ok.sum()>=3 else 0
            pitch[i]=round(float(np.clip(delta*68,-78,78)*(.3+.7*edge)),2)
            amp=np.percentile(level[i-4:i+5],75)
            volume[i]=round(float(np.clip((amp+15)*.29,-4,2.5)),2)
            air[i]=round(float(np.clip((-amp-14)*.009,0,.13)),3)
        if a==1736 or a==1763:
            for i in range(a,b,3): volume[i]=-6
        last=b
    for name,points in curves.items():
        points[last+2]=0
        group['parameters'][name]=dict(mode='linear',points=[v for t,y in sorted(points.items()) for v in (t*unit,y)])
    out=(job/'05_render').resolve()
    out.mkdir(exist_ok=True)
    data['renderConfig'].update(destination=str(out),filename='HALO_03',exportMixDown=False)
    for i,t in enumerate(data['tracks']): t['renderEnabled']=i==0

def report(job):
    m,a,c=np.loadtxt(job/'03_analysis/f0.csv',delimiter=',').T
    for v in ['02','03']:
        d=json.loads(next((job/'04_sv2').glob('HALO_'+v+'*.svp')).read_text(encoding='utf8'))
        g=d['library'][0]
        ref=np.zeros_like(m)
        end=0
        for n in g['notes']:
            i=n['onset']//14112000
            assert i>=end and n['duration']>0
            end=i+n['duration']//14112000
            ref[i:end]=n['pitch']
        valid=(c>.65)&(m>=51)&(m<=79)&(a>-31)
        print(v,len(g['notes']),round(100*np.mean(abs(m[valid]-ref[valid])<.75),2),'percent within 75 cents (score only)')
        assert d['tracks'][2]['mixer']['mute'] and all(Path(t['mainRef']['audio']['filename']).is_file() for t in d['tracks'][1:])
if __name__=='__main__':
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from lyric_project import build
    job=Path(sys.argv[1])
    folder=job/'04_sv2'
    build(next(folder.glob('HALO_01*.svp')),folder/'HALO_03_原唱校正.svp','phrases_v3.txt',express)
    report(job)
