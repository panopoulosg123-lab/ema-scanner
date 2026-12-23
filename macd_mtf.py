"""Five-timeframe MACD signal. Inputs: completed, close-labelled OHLC frames.
30m and 2h indices must be aligned to the same trading session.
"""
import pandas as pd
import numpy as np

def macd(frame):
    c = frame.Close.astype(float)
    m = c.ewm(span=12, adjust=False, min_periods=12).mean() - c.ewm(span=26, adjust=False, min_periods=26).mean()
    s = m.ewm(span=9, adjust=False, min_periods=9).mean()
    return pd.DataFrame({'m':m,'s':s,'h':m-s})

def scan(monthly, weekly, daily, h2, m30, require_lower_cross=True):
    if len(h2)<2 or len(m30)<5:
        return None
    end, start = h2.index[-1], h2.index[-2]
    if end-start != pd.Timedelta(hours=2):
        return None
    frames = [monthly, weekly, daily, h2, m30]
    frames = [f.loc[f.index<=end].sort_index() for f in frames]
    monthly, weekly, daily, h2, m30 = frames
    if min(map(len,frames))<35:
        return None
    a,b,c,d,e = map(macd,frames)
    window = m30.index[(m30.index>start)&(m30.index<=end)]
    if list(window)!=list(pd.date_range(start+pd.Timedelta(minutes=30),end,freq='30min')):
        return None
    for sign, direction in [(1,'LONG'),(-1,'SHORT')]:
        if not (sign*a.m.iloc[-1]>0 and sign*b.m.iloc[-1]>0):
            continue
        hist = sign*c.h.iloc[-3:]
        if not (hist.iloc[0]<hist.iloc[1]<hist.iloc[2] and hist.iloc[2]<=0):
            continue
        if not (sign*d.h.iloc[-2]<=0<sign*d.h.iloc[-1] and sign*d.m.iloc[-1]<0 and sign*d.s.iloc[-1]<0):
            continue
        crossed=False
        broken=False
        prices=m30.High if sign==1 else -m30.Low
        for stamp in window:
            i=m30.index.get_loc(stamp)
            if i<5:
                continue
            if sign*e.h.iloc[i-1]<=0<sign*e.h.iloc[i] and sign*e.m.iloc[i]>0 and sign*e.s.iloc[i]>0:
                crossed=True
            # Two bars on either side; pivot must be confirmed before breakout bar.
            pivots=[j for j in range(2,i-2) if prices.iloc[j]>prices.iloc[j-2:j].max() and prices.iloc[j]>prices.iloc[j+1:j+3].max()]
            if pivots:
                level=prices.iloc[pivots[-1]]
                if sign*m30.Close.iloc[i-1]<=level<sign*m30.Close.iloc[i]:
                    broken=True
        if broken and (crossed or not require_lower_cross):
            return {'direction':direction,'date':end.isoformat(),'price':float(m30.Close.iloc[-1])}
    return None
