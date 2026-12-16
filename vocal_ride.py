"""Gentle vocal riding, measured on the dry lead before compression."""
def ride_vocal(x,rate,np):
    hop=rate//100
    count=len(x)//hop
    power=np.mean(x[:count*hop].reshape(count,hop)**2,axis=1)
    def smooth(a,n):
        win=np.hanning(n)
        return np.convolve(a,win/win.sum(),'same')
    db=10*np.log10(smooth(power,13)+1e-10)
    t=np.arange(count)*.01
    # Keep the section contrast. Hold across consonants without raising silence.
    target=np.interp(t,[0,18,26,42.8,43.1,77.8,85,94],[-26.5,-26.5,-25,-25,-17,-17,-27.5,-27.5])
    peak=np.max(np.lib.stride_tricks.sliding_window_view(np.pad(db,3,mode='edge'),7),axis=1)
    active=np.clip((peak-target+14)/7,0,1)
    correction=np.clip(.77*(target-peak),-4.5,3.8)*active
    gain=smooth(correction,17)
    return x*10**(np.interp(np.arange(len(x)),np.arange(count)*hop,gain).astype('f')/20)


def shape_intro(x,rate,np,score):
    """Apply a short, smooth change in spectral balance and phrase level."""
    n=int(score[-1][0]*rate)
    t=np.arange(n)/rate
    times,volume,brightness=np.asarray(score).T
    # Symmetric lowpass for phase-aligned parallel tone shaping.
    k=np.arange(-64,65)
    h=np.sinc(2*1450*k/rate)*np.hanning(len(k))
    low=np.convolve(x[:n],h/h.sum(),'same')
    high=x[:n]-low
    x[:n]=(low+high*10**(np.interp(t,times,brightness)/20))*10**(np.interp(t,times,volume)/20)
    return x
