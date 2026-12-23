"""Experimental daily Elliott structure detector; completed OHLC bars only.
No trading orders. Pivot confirmation delay is explicit.
"""
import pandas as pd
import numpy as np

def scan_wave(frame, pivot=5, min_gap=10, max_gap=160):
    f=frame.sort_index().copy()
    if len(f)<200 or not f.index.is_unique:
        return []
    c=f.Close.astype(float)
    e8=c.ewm(span=8,adjust=False).mean()
    e21=c.ewm(span=21,adjust=False).mean()
    s50=c.rolling(50).mean()
    s200=c.rolling(200).mean()
    m=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    signal=m.ewm(span=9,adjust=False).mean()
    delta=c.diff()
    gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100-100/(1+gain/loss)
    events=[]
    for sign in (1,-1):
        # Mirror bullish reversal for bearish reversal.
        low=(f.Low if sign==1 else -f.High).to_numpy()
        high=(f.High if sign==1 else -f.Low).to_numpy()
        close=sign*c.to_numpy()
        mom=sign*m.to_numpy()
        osc=(rsi if sign==1 else 100-rsi).to_numpy()
        lows=[]; highs=[]; setup=None; cross200=None
        def emit(i,kind,**kw):
            events.append(dict(date=str(f.index[i]),direction='LONG' if sign==1 else 'SHORT',kind=kind,**kw))
        for i in range(2*pivot,len(f)):
            if sign*(e21.iloc[i-1]-s200.iloc[i-1])<=0<sign*(e21.iloc[i]-s200.iloc[i]):
                cross200=i
                emit(i,'ema21_sma200_cross')
            if sign*(m.iloc[i-1]-signal.iloc[i-1])<=0<sign*(m.iloc[i]-signal.iloc[i]):
                emit(i,'macd_signal_cross')
            if mom[i-1]<=0<mom[i]:
                emit(i,'macd_zero_cross')
            j=i-pivot
            islow=low[j]<min(low[j-pivot:j]) and low[j]<min(low[j+1:i+1])
            ishigh=high[j]>max(high[j-pivot:j]) and high[j]>max(high[j+1:i+1])
            if ishigh:
                if highs:
                    a=highs[-1]
                    if high[j]<high[a] and mom[j]>mom[a]:
                        emit(i,'hidden_continuation',pivot=str(f.index[j]),level=float(sign*high[j]),macd_zero=bool(mom[j]>0),sma200_opposed=bool(sign*(s200.iloc[j]-s200.iloc[j-5])<0))
                highs.append(j)
            if islow:
                for a in reversed(lows):
                    if j-a>max_gap: break
                    if j-a<min_gap: continue
                    between=[h for h in highs if a<h<j]
                    if low[j]<low[a] and mom[j]>mom[a] and between:
                        h=max(between,key=lambda k:high[k])
                        if setup is None or low[j]<setup['floor']:
                            setup=dict(a=a,b=j,h=h,floor=low[j],level=high[h],fired=False)
                            emit(i,'divergence_candidate',pivot=str(f.index[j]),reference=str(f.index[a]),breakout=float(sign*high[h]))
                        break
                if lows and low[j]>low[lows[-1]] and osc[j]<osc[lows[-1]]:
                    emit(i,'hidden_rsi_divergence',pivot=str(f.index[j]))
                if sign*e8.iloc[j]>sign*e21.iloc[j]>sign*s50.iloc[j] and low[j]<=sign*e8.iloc[j] and high[j]>=sign*e21.iloc[j]:
                    emit(i,'zone_candidate',pivot=str(f.index[j]),zone='BUY' if sign==1 else 'SELL',lower=float(min(e8.iloc[j],e21.iloc[j])),upper=float(max(e8.iloc[j],e21.iloc[j])))
                lows.append(j)
            if setup is None: continue
            b=setup['b']
            if low[i]<setup['floor']:
                setup=None
                continue
            hs=[h for h in highs if h>b]
            ls=[l for l in lows if l>b]
            structure=any(h1<l1<h2<l2 and high[h2]>high[h1] and low[l2]>low[l1]
                          for h1,h2 in zip(hs,hs[1:]) for l1,l2 in zip(ls,ls[1:]))
            aligned=sign*e8.iloc[i]>sign*e21.iloc[i]>sign*s50.iloc[i]
            rising=sign*(s50.iloc[i]-s50.iloc[i-5])>=0
            hidden= len(ls)>=2 and low[ls[-1]]>low[ls[-2]] and osc[ls[-1]]<osc[ls[-2]]
            if not setup['fired'] and structure and aligned and rising and close[i]>setup['level']:
                emit(i,'structure_confirmed',breakout=float(sign*setup['level']),ema21_sma200_since_low=bool(cross200 is not None and cross200>b and sign*(e21.iloc[i]-s200.iloc[i])>0),rsi_hidden=bool(hidden),macd_positive=bool(mom[i]>0),sma200_opposed=bool(sign*(s200.iloc[i]-s200.iloc[i-5])<0))
                setup['fired']=True
    return sorted(events,key=lambda x:x['date'])
