"""Use only envelope measurements of the reference. All audible breaths are HALO."""
import json

def blend(job,lead,t,read,F,np,tag):
    ref=read(job/'02_stems/reference.wav','highpass=f=120')[:len(t),0]
    air=read(job/'05_render/V9/V9_Breath.wav','highpass=f=185,lowpass=f=9500')[:len(t),0]
    cfg=json.loads((job/'04_sv2/V9.json').read_text(encoding='utf-8-sig'))
    hop=F//100
    def smooth(a,width):
        w=np.hanning(width)
        return np.convolve(a,w/w.sum(),'same')
    def envelope(x):
        p=np.mean(x[:len(x)//hop*hop].reshape(-1,hop)**2,axis=1)
        return 10*np.log10(smooth(p,25)+1e-10)
    a,b=envelope(lead),envelope(ref)
    changes=np.zeros_like(a)
    for start,end in cfg['phrases']:
        s=slice(round(start*100),round(end*100))
        valid=(a[s]>-33)&(b[s]>-25)
        delta=b[s]-a[s]
        if valid.sum()>8:
            changes[s]=np.where(valid,np.clip((delta-np.median(delta[valid]))*.38,-1.7,1.7),0)
    lead=lead*10**(np.interp(t,np.arange(len(a))/100,smooth(changes,35))/20)
    # Ease individual consonant attacks without moving the vowel onsets.
    for center,ms,db in ([] if tag=='V9-Level' else cfg['attacks']):
        w=ms/1000
        s=slice(round((center-w)*F),round((center+w)*F))
        lead[s]*=10**(db*np.hanning(len(t[s]))/20)
    for start,end,target in cfg['breaths']:
        s=slice(round((start-.08)*F),round((end+.06)*F))
        raw=air[s]
        db=10*np.log10(np.mean(raw**2)+1e-12)
        if db < -85:raise ValueError(f'No breath at {start}')
        fade=np.interp(t[s],[start-.08,start-.025,end,end+.06],[0,1,1,0])
        lead[s]+=raw*fade*10**((target-db+cfg['air_gain'] if tag=='V9-Level' else target-db+cfg['subtle_gain']+float(cfg['trim'].get(str(start),0)))/20)
    return lead
