if __name__ == "__main__":
    raise SystemExit("Historical experiment only. Use cover.py next JOB for the managed workflow.")
"""Mix the three separately rendered HALO stems, using only the backing as music."""
from pathlib import Path
import os,sys,subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.local/pkgs'))
import numpy as np

F=48000
ff=os.environ.get('FFMPEG','ffmpeg')
def run(*args,raw=None):
    return subprocess.run([ff,'-v','error','-n',*args],input=raw,stdout=subprocess.PIPE,check=True).stdout
def read(path,effects,channels=1):
    return np.frombuffer(run('-i',str(path),'-af',effects,'-ar',str(F),'-ac',str(channels),'-f','f32le','-'),'<f4').reshape(-1,channels)
def room(x,seed):
    rng=np.random.default_rng(seed)
    t=np.arange(int(1.65*F))/F
    h=rng.normal(size=len(t))*np.exp(-5.15*t)*(1-np.exp(-60*t))
    h[:int(.035*F)]=0
    h/=np.linalg.norm(h)
    for delay,value in [(0.048,.31),(.073,.24),(.104,.18)]:
        h[int((delay+rng.uniform(-.006,.006))*F)]+=value
    size=1<<(len(h)+F-1).bit_length()
    freq=np.fft.rfftfreq(size,1/F)
    H=np.fft.rfft(h,size)*np.minimum(1,freq/240)/(1+(freq/5900)**2)
    y=np.zeros(len(x)+size,dtype='f')
    for i in range(0,len(x),F):
        y[i:i+size]+=np.fft.irfft(np.fft.rfft(x[i:i+F],size)*H,size)
    return y[:len(x)]

def mix(job,tag):
    version=tag.split('-')[0]
    if version not in ('V6','V7','V7A','V7B','V7C','V7D','V7E','V8','V9'): version='V5'
    stems=job/'05_render'/version
    out=job/'06_mix'/tag
    if out.exists() and any(out.iterdir()): raise FileExistsError(out)
    out.mkdir(parents=True,exist_ok=True)
    music=read(job/'02_stems/backing.wav','volume=-4.4dB',2)
    n=len(music)
    comp='acompressor=threshold=0.088:ratio=2.35:attack=13:release=115:knee=2.6'
    level=tag.endswith('-Level')
    lead=read(stems/(version+'_Lead.wav'),'highpass=f=83,equalizer=f=300:t=q:w=1.1:g=-1.35,equalizer=f=3400:t=q:w=1.7:g=-1.55,highshelf=f=10700:g=1.0,'+('anull' if level else comp))[:n,0]
    if level:
        sys.path.insert(0,str(Path(__file__).resolve().parent))
        from vocal_ride import ride_vocal
        dry=ride_vocal(lead,F,np)
        if tag=='V8-intro-Level' or version=='V9':
            import json
            from vocal_ride import shape_intro
            dry=shape_intro(dry,F,np,json.loads((job/'04_sv2/V8-intro.json').read_text()))
        lead=np.frombuffer(run('-f','f32le','-ar',str(F),'-ac','1','-i','-','-af',comp,'-f','f32le','-',raw=dry.astype('<f4').tobytes()),'<f4')
    t=np.arange(n,dtype='f')/F
    gain=np.interp(t,[0,18,25,39,42.7,43,59,61,77.7,84,90,92.2],[6.9,6.9,5.3,5.3,5.5,3.05,3.05,3.05,3.05,7.6,7.6,8.0])
    lead=lead*10**(gain.astype('f')/20)
    ride=np.interp(t,[43,46,58,62,73,77],[.22,.26,.26,.32,.32,.36])
    if version!='V5':
        import json
        score=json.loads((job/'04_sv2'/(('V8' if version=='V9' else version[:2])+'.json')).read_text(encoding='utf-8-sig'))
        ride=np.interp(t,*np.array(score['double']).T)
    doubles=[]
    for side in 'LR':
        v=read(stems/(version+'_Double_'+side+'.wav'),'highpass=f=155,lowpass=f=9100,equalizer=f=3600:t=q:w=1.1:g=-2.5,'+comp)[:n,0]
        assert abs(v[:42*F]).max()<.001 and abs(v[79*F:]).max()<.001 and abs(v).max()>.03
        doubles.append(v*ride.astype('f'))
    L,R=doubles
    if version=='V9':
        from air_mix import blend
        lead=blend(job,lead,t,read,F,np,tag)
    send=lead+.62*(L+R)
    ambience=np.interp(t,[0,17,26,42,44,74,77,85,91,92],[.14,.18,.13,.14,.115,.13,.21,.15,.16,.26]).astype('f')
    if tag=='V8-intro-Level' or version=='V9':
        ambience*=np.interp(t,[0,9,12.9,17.8,19],[1.32,1.35,1.44,1.38,1])
    x=music.copy()
    for i,(a,b) in enumerate([(L,R),(R,L)]):
        x[:,i]+=lead+.94*a+.21*b+room(send*ambience,57+i)
    master=out/('HALO_'+version+'.wav')
    run('-f','f32le','-ar','48000','-ac','2','-i','-','-af','volume=2.2dB,alimiter=limit=0.86:level=false:attack=5:release=85:latency=true','-c:a','pcm_s24le',str(master),raw=x.astype('<f4').tobytes())
    run('-i',str(master),'-b:a','320k',str(master.with_suffix('.mp3')))
    run('-i',str(master),str(master.with_suffix('.flac')))
    print(out)
if __name__=='__main__':mix(Path(sys.argv[1]),sys.argv[2])
