if __name__ == "__main__":
    raise SystemExit("Historical experiment only. Use cover.py next JOB for the managed workflow.")
"""Draft monophonic MIDI from the reference vocal, with a 120 BPM time grid."""
import sys,wave,struct,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'.local/pkgs'))
import numpy as np

def vlq(n):
    b=[n&127]
    while n>127:
        n >>= 7
        b.insert(0,128|(n&127))
    return bytes(b)

def extract(job):
    with wave.open(str(job/'02_stems/reference.wav')) as f:
        assert f.getparams()[:3]==(2,2,44100)
        x=np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).mean(1)/32768
    pitches=[]
    for pos in range(0,len(x)-2646,441):
        y=x[pos:pos+2646]
        p=0
        if np.mean(y*y)>0.00055:
            a=np.fft.irfft(abs(np.fft.rfft((y-y.mean())*np.hanning(len(y)),8192))**2)
            peaks=np.where((a[1:500]>a[:499])&(a[1:500]>=a[2:501]))[0]+1
            peaks=peaks[(peaks>=44)&(a[peaks]>.48*a[0])]
            if peaks.size:
                lag=peaks[np.argmax(a[peaks]*np.exp(-peaks/1600))]
                p=69+12*np.log2(44100/lag/440)
        pitches.append(p)
    smooth=np.median(np.lib.stride_tricks.sliding_window_view(np.pad(pitches,4),9),axis=1)
    notes=[]
    i=0
    while i<len(smooth):
        j=i+1
        while j<len(smooth) and abs(smooth[j]-np.median(smooth[max(i,j-12):j]))<1.15:
            j+=1
        if smooth[i] and j-i>=7:
            notes.append((i+3,j+3,round(float(np.median(smooth[i:j])))))
        i=j
    data=bytearray.fromhex('00 ff 51 03 07 a1 20')
    last=0
    for start,end,pitch in notes:
        data+=vlq(round(start*9.6)-last)+bytes([144,pitch,90])
        last=round(end*9.6)
        data+=vlq(last-round(start*9.6))+bytes([128,pitch,0])
    data+=bytes.fromhex('00 ff 2f 00')
    folder=job/'03_analysis'
    folder.mkdir(exist_ok=True)
    with (folder/'melody_draft.mid').open('xb') as out:
        out.write(struct.pack('>4sIHHH4sI',b'MThd',6,0,1,480,b'MTrk',len(data))+data)
    with (folder/'notes_draft.json').open('x') as out:
        json.dump(dict(unit='centiseconds',columns=['start','end','midi'],notes=notes),out)
    print(len(notes),notes[:3],notes[-3:])

if __name__=='__main__':
    extract(Path(sys.argv[1]))
