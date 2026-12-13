"""Non-trading study. Daily MACD signal cross after a positive alignment.
Features use only completed candles. All returns start on the next daily open.
"""
import json,sys
from pathlib import Path
import numpy as np
import pandas as pd
from wave3_research import averages
from wave1_macd_research import macd_pivots

END=pd.Timestamp('2026-12-13')
START=END-pd.Timedelta(days=720)
N=18
OUT=Path('events')

def close_times(d,sessions):
    if sessions is None:return d.index+pd.Timedelta(days=1)
    ends={b.tz_localize(None).normalize():b.tz_localize(None) for _,b in sessions}
    return pd.DatetimeIndex([ends.get(z,z+pd.Timedelta(days=1)) for z in d.index])

def state(f,dt):
    # Precompute phase extremes with their confirmation indices.
    g=averages(f)
    h=g.macd.to_numpy()
    idx=np.searchsorted(f.index,dt,side='right')-1
    zero=np.flatnonzero((h[1:]>0)&(h[:-1]<=0))+1
    piv=macd_pivots(f)
    return dict(f=f,h=h,ph=g['hist'].to_numpy(),idx=idx,
        ema=((g.e8>g.e21)&(g.e21>g.e50)).to_numpy(),
        c=f.Close.to_numpy(),zero=zero,confirmation=np.array(list(piv),dtype=int),piv=list(piv.values()))

def flags(u,dt,prior,begin,i,weekly_start,daily_start):
    f,h,c=u['f'],u['h'],u['c']
    j=u['idx'][i];j0=u['idx'][begin-1];jp=u['idx'][prior]
    if jp<100 or j<=j0 or dt[i]-f.index[j]>pd.Timedelta(hours=6):return None
    if not np.isfinite(h[j]):return None
    zs=u['zero'];before=zs[zs<=j0]
    aligned=bool(np.any(h[jp:j0+1]>0))
    ordered=bool(len(before) and weekly_start<daily_start and daily_start<f.index[before[-1]] and f.index[before[-1]]>=dt[prior])
    recent=zs[(zs>j0)&(zs<=j)]
    up=bool(h[j]>0 and len(recent))
    n=np.searchsorted(u['confirmation'],j,side='right')
    if n<4:return None
    last=u['piv'][n-4:n]
    # The latest known price high and its confirmation, even when the new leg is not finished.
    hi_idx=n-1 if last[-1][0]==1 else n-2
    _,b,price=u['piv'][hi_idx]
    conf=u['confirmation'][hi_idx]
    above=bool(c[j]>price)
    # Price may have broken before or after the upward centerline cross.
    br=bool(up and above and np.any(c[max(j0,conf-1):j]<=price))
    abc=False;A=B=C=origin=np.nan
    if last[-1][0]==-1:
        (_,pt,origin),(_,at,A),(_,bt,B),(_,ct,C)=last
        # A to C must be in the correction. A pivot is visible only after a phase cross.
        abc=bool(at>j0 and origin>B>A and C<=A and ct>bt and B>C)
    return dict(aligned=aligned,ordered=ordered,positive=h[j]>0,recross=up,breakout=br,
        abc=abc,abc_break=abc and br,ema=bool(u['ema'][j]),hist=u['ph'][j]>0,
        level=price,close=c[j],macd=h[j],origin=origin,A=A,B=B,C=C,
        signal_time=f.index[j],up_time=f.index[recent[-1]] if up else None)

def analyze(d,f4,f2,m,t,sessions):
    dt=close_times(d,sessions);d1=averages(d)
    w=d.resample('W-SUN').agg(dict(Open='first',High='max',Low='min',Close='last')).dropna()
    wt=w.index+pd.Timedelta(days=1)
    wm=averages(w).macd.set_axis(wt)
    wk=wm.reindex(dt,method='ffill',tolerance=pd.Timedelta(days=12)).to_numpy()
    wc=wt[(wm>0)&(wm.shift()<=0)]
    hist=d1['hist'].to_numpy();dm=d1.macd.to_numpy();atr=d1.atr.to_numpy()
    poscross=np.flatnonzero((dm[1:]>0)&(dm[:-1]<=0))+1
    turn=np.flatnonzero((hist[1:]>0)&(hist[:-1]<=0))+1
    decline=np.flatnonzero((hist[1:]<0)&(hist[:-1]>=0))+1
    states=[state(f,dt) for f in (f4,f2)]
    events=[]
    for i in turn:
        if i<300 or dt[i]<START or dt[i]>END or not (wk[i]>0):continue
        k=np.searchsorted(decline,i)-1
        if k<0:continue
        begin=decline[k]
        if begin<1 or dm[begin-1]<=0 or not np.all(wk[begin-1:i+1]>0):continue
        wt0=wc[wc<=dt[begin-1]]
        dz=poscross[poscross<=begin-1]
        if not len(wt0) or not len(dz):continue
        prior=max(int(dz[-1]),int(np.searchsorted(dt,wt0[-1])))
        if prior>=begin or not np.all(dm[prior:begin]>0):continue
        # Restrict the alignment check to observed overlapping history, without
        # treating an unobserved lower-timeframe cross as part of strict ordering.
        prior=max(prior,int(np.searchsorted(dt,max(f4.index[100],f2.index[100]))))
        if prior>=begin:continue
        trough=float(np.min(dm[begin:i+1]/atr[begin:i+1]))
        if trough>.10:continue
        kind='near' if trough>=0 else 'back' if dm[i]>=0 else 'shallow' if trough>=-.25 else 'deep'
        row=dict(ticker=t,market=m,day=dt[i],start=dt[begin],w=wk[i],d=dm[i],ds=dm[i]-hist[i],
                 w_up=wt0[-1],d_up=dt[dz[-1]],low_atr=trough,kind=kind,level=d.High.iloc[dz[-1]:begin].max())
        for label,u in zip(['h4','h2'],states):
            v=flags(u,dt,prior,begin,i,wt0[-1],dt[dz[-1]])
            if v is None:break
            row.update({label+'_'+z:y for z,y in v.items()})
        else:events.append((i,row))
    return events,dt,dm,wk

def outcomes(d,events,dt,dm,wk):
    """No forward observations in analyze(). Denominators require the entire horizon."""
    o=d.Open.to_numpy();c=d.Close.to_numpy()
    for i,x in events:
        for n in (5,10,20):
            if i+n>=len(d) or dt[i+n]>END:continue
            f=slice(i+1,i+1+n)
            positive=np.flatnonzero(dm[f]>0)
            x['zero'+str(n)]=int(bool(len(positive))) if dm[i]<0 else np.nan
            x['still'+str(n)]=int(dm[i+n]>0)
            x['ret'+str(n)]=100*(c[i+n]/o[i+1]-1)-.30
            x['peak'+str(n)]=int(np.any(c[f]>x['level']))
            x['trend'+str(n)]=int(np.any((dm[f]>0)&(c[f]>x['level'])&(np.minimum.accumulate(wk[f])>0)))
            if n==10 and len(positive) and dm[i]<0:x['wait10']=int(positive[0]+1)
        yield x

def aggregate_h2(f,market,now,sessions=None):
    """Labels are close timestamps UTC. Stocks use session-anchored bars, including the final shorter exchange candle."""
    from official_h4 import clean,ts,EQUITY,HOUR,COLS,schedule
    TWO=pd.Timedelta(hours=2)
    f=clean(f);now=ts(now)
    if market in EQUITY:
        sessions=schedule(market,now) if sessions is None else sessions
        opens=np.array([a.value for a,b in sessions]);closes=np.array([b.value for a,b in sessions])
        pos=np.searchsorted(opens,f.index.asi8,side='right')-1
        valid=(pos>=0)
        pos=np.maximum(pos,0);valid&=f.index.asi8<closes[pos]
        f=f.iloc[np.flatnonzero(valid)].copy();pos=pos[valid]
        if not len(f):raise ValueError('no hourly rows during sessions')
        a=pd.DataFrame({'session':pos,'time':f.index.asi8})
        first=a.groupby('session').time.transform('min').to_numpy()
        # Provider session-open anchoring may differ from auction schedule by <=30 min.
        valid=(first-opens[pos]>=0)&(first-opens[pos]<=pd.Timedelta(minutes=30).value)
        valid&=(f.index.asi8-first)%HOUR.value==0
        f=f.iloc[np.flatnonzero(valid)].copy();pos=pos[valid];first=first[valid]
        if not len(f):raise ValueError('no aligned regular-session hours')
        start=first+((f.index.asi8-first)//TWO.value)*TWO.value
        end=np.minimum(start+TWO.value,closes[pos])
    else:
        start=f.index.floor('2h').asi8;end=start+TWO.value
    frame=f.assign(bucket=pd.to_datetime(end,utc=True),start=start,stamp=f.index.asi8)
    frame=frame[frame.bucket<=now-pd.Timedelta(minutes=5)]
    if frame.empty:raise ValueError('no completed H2 windows')
    grouped=frame.groupby('bucket',sort=True);out=grouped.agg(
        Open=('Open','first'),High=('High','max'),Low=('Low','min'),Close=('Close','last'),Volume=('Volume','sum'),
        hours=('stamp','size'),lo=('stamp','min'),hi=('stamp','max'),start=('start','first'))
    expected=np.ceil((out.index.asi8-out.start.to_numpy())/HOUR.value).astype(int)
    consecutive=(out.hi-out.lo)==(out.hours-1)*HOUR.value
    if market in EQUITY or market=='Crypto':
        ok=(out.hours==expected)&(out.lo==out.start)&consecutive
    else:
        # FX/futures can have maintenance breaks and short opening/closing buckets.
        # Retain only contiguous observed hours, never unfinished UTC buckets.
        ok=(out.hours>=1)&(out.hours<=2)&consecutive
    out=out.loc[ok,COLS+['hours']].copy()
    out.index=out.index.tz_localize(None)
    return out

def scan(part):
    import official_h4 as h4
    import opportunity_test as data
    data.END=END
    end=END.tz_localize('UTC')
    universe=json.loads(Path('official_universe.json').read_text())
    assert len(universe)==1669
    items=universe[part::N]
    sessions={m:h4.schedule(m,end) for m in set(t['market'] for t in items) if m in h4.EQUITY}
    rows=[];cover=[]
    for i,obj in enumerate(items,1):
        m,t=obj['market'],obj['ticker']
        try:
            d=data.daily(t)
            raw=h4.yf.download(t,start=START.tz_localize('UTC').to_pydatetime(),end=end.to_pydatetime(),
               interval='1h',auto_adjust=True,progress=False,threads=False,timeout=25,prepost=False)
            f4=h4.aggregate(raw.copy(),m,end,sessions.get(m))
            f2=aggregate_h2(raw.copy(),m,end,sessions.get(m))
            if min(len(f4),len(f2))<250 or len(d)<300:raise ValueError('short history')
            if END-min(f4.index[-1],f2.index[-1],d.index[-1])>pd.Timedelta(days=7):raise ValueError('stale')
            x=list(outcomes(d,*analyze(d,f4,f2,m,t,sessions.get(m))))
            rows.extend(x)
            cover.append(dict(ticker=t,market=m,status='ok',bars4=len(f4),bars2=len(f2),n=len(x)))
        except Exception as exc:
            if len(cover)<3:print('SKIP',t,type(exc).__name__,str(exc)[:130])
            cover.append(dict(ticker=t,market=m,status='error',reason=str(exc)[:120]))
        if i%20==0:print('PROGRESS',part,i,len(rows),flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(cover).to_csv(OUT/f'cov_{part}.csv.gz',index=False)
    assert rows
    result=pd.DataFrame(rows)
    result.to_csv(OUT/f'events_{part}.csv.gz',index=False,float_format='%.12g')
    print('SHARD',part,len(rows),len(items),int(result.h4_breakout.sum()))
if __name__=='__main__':scan(int(sys.argv[1]))
