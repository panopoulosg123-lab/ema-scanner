"""Independent MACD 12/26/9 near-touch detector. Inputs are closed bars only."""
import numpy as np

def detect(d):
    hist=d['hist'].to_numpy(float)
    macd=d['macd'].to_numpy(float)
    atr=d['atr'].to_numpy(float)
    signals=np.zeros(len(d),dtype=np.int8)
    if len(d)<10:return signals
    for side in (1,-1):
        gap=np.lib.stride_tricks.sliding_window_view(side*hist,10)
        previous=gap[:,:9]
        peak=previous.max(1)
        dist=previous[:,-1]
        speed=-np.diff(previous[:,-4:],axis=1)
        scale=atr[8:-1]
        ok=((previous.min(1)>0)&(scale>0)&(peak>=.15*scale)&
            (dist<=np.minimum(.1*scale,.2*peak))&
            (speed[:,0]>speed[:,1])&(speed[:,1]>speed[:,2])&(speed[:,2]>0)&
            (gap[:,9]-dist>=.01*scale)&(side*np.diff(macd[8:])>0))
        signals[9:][ok]=side
    return signals

def latest(d):
    s=detect(d.iloc[-10:])[-1] if len(d)>=10 else 0
    return 'LONG' if s==1 else 'SHORT' if s==-1 else None
