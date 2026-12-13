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
from mtf_zero_events import phase_peaks, align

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
    # Repeat to count *all* eligible H4 observations, not only crossings.
    # Negative offsets are descriptive only. No trades use future daily values.
    active=a.base & a.live
    both=a.start & a.dp
    exact=a.time==a.dtime
    up=a.signalup.eq(True)
    rows=[]
    for group,mask in [('up',active&up),('no_up',active&~up),('rise_no_up',active&~up&a.rise)]:
        cov[group+'_bars']=int(mask.sum())
        cov[group+'_zero']=int((mask&a.start).sum())
        cov[group+'_break']=int((mask&both).sum())
        cov[group+'_m']=int((mask&a.start&a.dm).sum())
        cov[group+'_days']=a.loc[mask,'dtime'].nunique()
        cov[group+'_exact']=int((mask&exact).sum())
        cov[group+'_exact_zero']=int((mask&exact&a.start).sum())
        cov[group+'_exact_break']=int((mask&exact&both).sum())
    for i in np.flatnonzero(active & exact & up):
        e=dict(ticker=ticker,market=market,day=f.index[i],cut=a.cut.iat[i],bar=i)
        for k in range(-3,4):
            j=i+k
            if j<0 or j>=len(a) or not active.iat[j] or a.cut.iat[j]!=a.cut.iat[i]:continue
            e['z'+str(k)]=int(a.start.iat[j])
            e['p'+str(k)]=int(both.iat[j])
            e['m'+str(k)]=int(a.start.iat[j] and a.dm.iat[j])
        rows.append(e)
    return pd.DataFrame(rows),cov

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
    print('SHARD',part,len(rows),len(items),len(result),sum(v.get('up_break',0) for v in cover))
if __name__=='__main__':scan(int(sys.argv[1]))
