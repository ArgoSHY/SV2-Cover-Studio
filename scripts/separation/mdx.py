"""Stereo MDX HQ3, local CPU inference on an existing converted job."""
import sys, json, hashlib, wave, time
from pathlib import Path
root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / ".local/pkgs"))
import numpy as np
import onnxruntime as ort

N, H, T = 6144, 1024, 256
L = H*(T-1)
window = np.hanning(N+1)[:-1].astype('f')

def predict(session, block):
    frames = np.lib.stride_tricks.sliding_window_view(
        np.pad(block, ((0,0),(N//2,N//2)), mode="reflect"), N, axis=1)[:,::H]
    z = np.fft.rfft(frames*window, axis=-1)[:,:,:-1]
    x = np.stack([z.real,z.imag],axis=1).reshape(1,4,T,N//2).transpose(0,1,3,2).copy()
    x[:,:,:3] = 0
    key = session.get_inputs()[0].name
    y = (session.run(None,{key:x})[0]-session.run(None,{key:-x})[0])[0]*0.5
    f = np.fft.irfft((y[::2]+1j*y[1::2]).transpose(0,2,1), n=N)*window
    buf = np.zeros((2,L+N),'f')
    weight = np.zeros(L+N,'f')
    for i in range(T):
        s = slice(i*H,i*H+N)
        buf[:,s] += f[:,i]
        weight[s] += window**2
    return buf[:,N//2:-N//2]/weight[N//2:-N//2]

def main(job):
    meta = job/'job.json'
    info = json.loads(meta.read_text())
    model = root/'models/UVR-MDX-NET-Inst_HQ_3.onnx'
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    if digest != '317554b07fe1ea5279a77f2b1520a41ea4b93432560c4ffd08792c30fddf9adc':
        raise ValueError('Unexpected model')
    if info['stage'] != 'converted':
        raise ValueError('Expected converted job')
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 6
    session = ort.InferenceSession(str(model), opt, providers=['CPUExecutionProvider'])
    with wave.open(str(job/'01_audio/source.wav')) as f:
        if f.getparams()[:3] != (2,2,44100): raise ValueError('Expected stereo PCM16 44100')
        src = np.frombuffer(f.readframes(f.getnframes()),'<i2').reshape(-1,2).T / np.float32(32768)
    n = src.shape[1]
    pad = L//2
    data = np.pad(src,((0,0),(pad,L)))
    acc = np.zeros_like(data)
    weight = np.zeros(data.shape[1],'f')
    win = np.hanning(L).astype('f')
    start = time.monotonic()
    for i in range(0,n+pad,pad):
        acc[:,i:i+L] += predict(session,data[:,i:i+L])*win
        weight[i:i+L] += win
        print(i//pad+1,round(time.monotonic()-start,1),flush=True)
    backing = acc[:,pad:pad+n]/weight[pad:pad+n]*1.022
    vocal = src-backing
    gain = min(1.,.999/max(float(abs(backing).max()),float(abs(vocal).max()),1e-9))
    folder = job/'02_stems'
    folder.mkdir(exist_ok=True)
    for name,track in [('reference',vocal),('backing',backing)]:
        pcm = np.rint(track.T*gain*32768).astype('<i2')
        with (folder/(name+'.wav')).open('xb') as stream, wave.open(stream,'wb') as w:
            w.setparams((2,2,44100,0,'NONE',''))
            w.writeframes(pcm.tobytes())
    info.update(stage='sv2',model=model.name,sha256=digest,gain=gain)
    meta.write_text(json.dumps(info,indent=2))
    print(json.dumps(info))

if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
