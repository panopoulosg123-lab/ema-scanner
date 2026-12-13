"""One-off event study, no alerts. Official universe, adjusted prices, close times UTC.
For a down-cross of daily MACD with positive weekly MACD, measure the H4 up-cross
and a first closing break over the prior completed MACD phase peak. Also retain
unfiltered H4 up-crosses and offsets 1 to 3 to compare fixed hypotheses.
"""
import json,sys
from pathlib import Path
import numpy as np
import pandas as pd
from wave3_research import averages

END=pd.Timestamp('2026-12-13')
START=END-pd.Timedelta(days=720)
N=18
OUT=Path('events')
def phase_peaks(h,macd,hist):
    # A phase starts on crossing the signal. As in wave1_macd_research.macd_pivots,
    # skip the first incomplete phase and carry ties forward.
    sign=np.sign(hist).replace(0,np.nan).ffill()
    up=(sign.eq(1)&sign.shift().eq(-1))
    down=(sign.eq(-1)&sign.shift().eq(1))
    g=up.cumsum()
    phase=pd.DataFrame({'price':h.High,'indicator':macd}).where(sign.eq(1)&g.gt(0),axis=0)
    peaks=phase.groupby(g).cummax().ffill().shift().where(down,axis=0).ffill()
    return peaks

def align(f,d,market,sessions):
    # Daily dates from equity exchanges use the regular session close. Otherwise
    # use the next UTC midnight. A week ending Sunday is known on Monday UTC.
    dd=averages(d)
    w=d.resample('W-SUN').agg(dict(Open='first',High='max',Low='min',Close='last')).dropna()
    wt=w.index+pd.Timedelta(days=1)
    wm=averages(w).macd.set_axis(wt)
    if sessions is None:
        dt=d.index+pd.Timedelta(days=1)
    else:
        lookup={b.tz_localize(None).normalize():b.tz_localize(None) for a,b in sessions}
        dt=pd.DatetimeIndex([lookup.get(q,q+pd.Timedelta(days=1)) for q in d.index])
    daily=dd.macd.set_axis(dt)
    down=(daily.shift()>=0)&(daily<0)
    info=pd.DataFrame({'d':daily,'slope':daily.diff(),'dh':dd['hist'].set_axis(dt),
        'signalup':(dd['hist'].shift().le(0)&dd['hist'].gt(0)).set_axis(dt),
        'down':down,'dailyup':daily.shift().le(0)&daily.gt(0),
        'cut':pd.Series(dt,index=dt).where(down).ffill(),
        'wcut':wm.reindex(dt,method='ffill').where(down).ffill(),
        'dtime':dt,'dcount':np.arange(len(dt))},index=dt)
    info['age']=info.dcount-info.dcount.where(down).ffill()
    info['wmin']=wm.reindex(dt,method='ffill').groupby(down.cumsum()).cummin()
    synced=info.reindex(f.index,method='ffill',tolerance=pd.Timedelta(days=6))
    synced['w']=wm.reindex(f.index,method='ffill',tolerance=pd.Timedelta(days=12))
    synced['wtime']=pd.Series(wt,index=wt).reindex(f.index,method='ffill')
    synced['wcount']=np.searchsorted(wt,f.index,side='right')
    return synced

def study(f,d,market,ticker,sessions):
    a=align(f,d,market,sessions)
    g=averages(f)
    mac=g.macd
    peak=phase_peaks(f,mac,g['hist'])
    a['p']=peak.price
    a['mp']=peak.indicator
    a['h']=mac
    a['ph']=mac.shift()
    a['c']=f.Close
    a['pc']=f.Close.shift()
    a['atr']=g.atr
    a['bar']=np.arange(len(f))
    a['time']=f.index
    a['market']=market
    a['ticker']=ticker
    a['start']=mac.gt(0)&mac.shift().le(0)
    a['cross_at']=a.bar.where(a.start).ffill()
    a['delay']=a.bar-a.cross_at
    a['live']=(a.w>0)&(a.d<0)&(a.wcut>0)&(a.wmin>0)&(a.cut>=f.index[100])
    a['base']=(a.bar>=100)&(a.dcount>=100)&(a.wcount>=60)&a.w.notna()&a.d.notna()&a.p.notna()&a.mp.notna()
    a['rise']=a.slope.gt(0)
    a['dp']=a.c.gt(a.p)&a.pc.le(a.p)
    a['dm']=a.h.gt(a.mp)&a.ph.le(a.mp)
    a['over']=a.c.gt(a.p)
    # First qualifying daily corrections for which at least one aligned H4 is available.
    corrections=a[a.live&a.base].drop_duplicates('cut')
    ready=a[a.base]
    if ready.empty:raise ValueError('no simultaneous history after warm-up')
    latest=ready.time.iat[-1]
    if END-latest>pd.Timedelta(days=7):raise ValueError('no recent data')
    cov=dict(ticker=ticker,market=market,status='ok',first=ready.time.iat[0],last=latest,
             bars=len(ready),corr=len(corrections),complete=int((corrections.cut<latest-pd.Timedelta(days=30)).sum()))
    # Include the trigger and at most 3 further bars while the MACD remains positive.
    events=a[a.base & a.delay.between(0,3) & a.h.gt(0)].copy()
    events['ref']=a.p.where(a.start).ffill().reindex(events.index)
    events['mref']=a.mp.where(a.start).ffill().reindex(events.index)
    o,hi,lo,c=f[['Open','High','Low','Close']].to_numpy(float).T
    for k in (3,5,10,20):
        events['f'+str(k)]=(100*(f.Close.shift(-k)/f.Open.shift(-1)-1)).reindex(events.index)
    out=[]
    for i in events.bar:
        # Only evaluate fixed, complete 20-bar windows for the stop/target comparison.
        if i+20>=len(f):out.append((np.nan,'open',np.nan));continue
        entry=o[i+1];risk=1.5*g.atr.iat[i];stop=entry-risk;target=entry+2*risk
        if not (stop>0 and risk>0):out.append((np.nan,'invalid',np.nan));continue
        for j in range(i+1,i+21):
            if o[j]<=stop:price=o[j];reason='gap';break
            if o[j]>=target:price=target;reason='target';break
            if lo[j]<=stop:price=stop;reason='stop';break
            if hi[j]>=target:price=target;reason='target';break
        else:price=c[j];reason='timeout'
        out.append((100*(price/entry-1),reason,j))
    events[['gross','exit','exitbar']]=pd.DataFrame(out,index=events.index,columns=['gross','exit','exitbar'])
    assert (events.dtime<=events.time).all() and (events.wtime<=events.time).all()
    return events,cov

def scan(part):
    import official_h4 as h4
    import opportunity_test as data
    data.END=END
    end=END.tz_localize('UTC')
    universe=json.loads(Path('official_universe.json').read_text())
    assert len(universe)==1669 and len(set(t['ticker'] for t in universe))==1669
    items=universe[part::N]
    sessions={m:h4.schedule(m,end) for m in set(t['market'] for t in items) if m in h4.EQUITY}
    rows=[];cover=[]
    for i,obj in enumerate(items,1):
        m,t=obj['market'],obj['ticker']
        try:
            d=data.daily(t)
            f=h4.download(t,m,end,sessions.get(m))
            if len(f)<250 or len(d)<300:raise ValueError('short history')
            e,cv=study(f,d,m,t,sessions.get(m))
            rows.append(e);cover.append(cv)
        except Exception as exc:
            if len(cover)<3:print('SKIP',t,type(exc).__name__,str(exc)[:100])
            cover.append(dict(ticker=t,market=m,status='error',reason=str(exc)[:120]))
        if i%20==0:print('PROGRESS',part,i,len(rows),flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(cover).to_csv(OUT/f'cov_{part}.csv.gz',index=False)
    assert rows
    result=pd.concat(rows,ignore_index=True)
    result.to_csv(OUT/f'events_{part}.csv.gz',index=False,float_format='%.14g')
    print('SHARD',part,len(rows),len(items),len(result),int((result.start&result.live&result.dp).sum()))
if __name__=='__main__':scan(int(sys.argv[1]))
