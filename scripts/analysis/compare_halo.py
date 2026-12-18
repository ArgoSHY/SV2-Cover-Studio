"""Compare zero-aligned lead exports on identical reliable frames."""
import sys,json,subprocess,os
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.local/pkgs'))
import numpy as np

def read(path):
    data=subprocess.check_output([os.environ.get('FFMPEG','ffmpeg'),'-v','error','-i',str(path),'-ar','44100','-ac','1','-f','f32le','-'])
    return np.frombuffer(data,'<f4')

def compare(job,tags=('V6','V7')):
    f,level,conf=np.loadtxt(job/'03_analysis/f0.csv',delimiter=',').T
    indices=np.where((level>-34)&(conf>.83)&(f>42)&(f<89))[0]
    errors=[]
    for tag in tags:
        x=np.pad(read(job/'05_render'/tag/(tag+'_Lead.wav')),1323)
        win=np.hanning(2646)
        err=np.full(len(indices),np.nan)
        for i,k in enumerate(indices):
            frame=x[k*441:k*441+2646]
            if len(frame)!=2646 or np.mean(frame**2)<1e-5:continue
            ac=np.fft.irfft(abs(np.fft.rfft(frame*win,8192))**2)[:501]
            ac/=ac[0]+1e-12
            p=np.flatnonzero((ac[1:-1]>ac[:-2])&(ac[1:-1]>=ac[2:]))+1
            p=p[(p>=49)&(ac[p]>.8)]
            if not len(p):continue
            m=p[np.argmax(ac[p]*np.exp(-p/1200))]
            lag=m+.5*(ac[m-1]-ac[m+1])/(ac[m-1]-2*ac[m]+ac[m+1])
            err[i]=abs(100*(69+12*np.log2(44100/lag/440)-f[k]))
        errors.append(err)
    assert len(errors)==2
    a,b=errors
    common=(a<200)&(b<200)
    out={}
    for name,s,e in [('all',0,9500),('verse',0,4300),('chorus',4300,8000),('outro',8500,9500)]:
        mask=common&(indices>=s)&(indices<e)
        out[name]=dict(frames=int(mask.sum()),medianAbsoluteCents=[round(float(np.median(v[mask])),2) for v in errors])
    print(json.dumps(out))
if __name__=='__main__':compare(Path(sys.argv[1]),sys.argv[2:] or ['V6','V7'])
