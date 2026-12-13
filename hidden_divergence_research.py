"""One-off LONG/SHORT event study, MACD(12,26,9). No production imports in detection.
The universe is fixed. No parameter tuning, no orders, no notifications.
Primary arm: weekly regime, daily retracement & price structure, H4 cross while
still on opposite side of zero. Compare like-for-like H4 price swings with and
without hidden divergence. Secondary arm: await H4 centreline + price breakout.
"""
import json,sys
from pathlib import Path
import numpy as np
import pandas as pd
from wave3_research import averages
from wave1_macd_research import macd_pivots
from fractal_macd import close_times,aggregate_h2
END=pd.Timestamp('2026-12-13')
START=END-pd.Timedelta(days=720)
DIR=Path('hd_parts')
N=18
COST=.30
LIMIT=20
TD=pd.Timedelta

def prepare(d,f,two,sessions):
    dt=close_times(d,sessions)
    w=d.resample('W-SUN').agg(dict(Open='first',High='max',Low='min',Close='last')).dropna()
    wt=w.index+TD(days=1)
    g=averages(f);b=averages(d);s=averages(two)
    return dict(dt=dt,wt=wt,idx=f.index,ii=two.index,
        w=averages(w).macd.to_numpy(),d=b.macd.to_numpy(),dh=b['hist'].to_numpy(),
        da=b.atr.to_numpy(),lo=d.Low.to_numpy(),hi=d.High.to_numpy(),
        p=macd_pivots(d),hp=macd_pivots(f),h=g.macd.to_numpy(),hh=g['hist'].to_numpy(),
        high=f.High.to_numpy(),low=f.Low.to_numpy(),c=f.Close.to_numpy(),atr=g.atr.to_numpy(),
        fast=g.e8.to_numpy(),mid=g.e21.to_numpy(),slow=g.e50.to_numpy(),
        m2=s.macd.to_numpy(),h2=s['hist'].to_numpy())

def daily_leg(a,j,side,dk):
    # Last corrective phase that has actually begun. The last bar may already
    # have turned back through signal, but MACD must still be near/beyond zero.
    if j<100 or not np.isfinite(a['da'][j]) or a['da'][j]<=0:return
    if side*a['d'][j]>.1*a['da'][j]:return
    q=np.searchsorted(dk,j,side='right')-1
    if q<1:return
    # Dict values describe the leg just ENDED, keyed by its confirmation bar.
    if a['p'][dk[q]][0]!=side:q-=1
    if q<1:return
    start=dk[q]
    _,old,prior=a['p'][dk[q-1]]
    if side*a['d'][start-1]<=0:return
    cur=np.min(a['lo'][start:j+1]) if side==1 else np.max(a['hi'][start:j+1])
    if side*(cur-prior)<=0:return
    return start,prior,cur

def detect(a):
    result=[];prev={};hp=list(a['hp'].items());dk=np.array(list(a['p']))
    idx,dt,wt=a['idx'],a['dt'],a['wt']
    for u,(i,(kind,k,level)) in enumerate(hp):
        side=-kind
        # The oscillator is taken at the price extreme, never at an independently
        # optimized timestamp. Only negative lows / positive highs qualify.
        if side*a['h'][k]>=0:continue
        old=prev.get(side)
        prev[side]=(k,level,a['h'][k])
        if old is None or i<100 or u<1 or side*a['h'][i]>=0:continue
        k0,p0,m0=old
        if side*(level-p0)<=0:continue
        if side==1 and a['low'][i]<level or side==-1 and a['high'][i]>level:continue
        now=idx[i]
        j=dt.searchsorted(now,side='right')-1
        w=wt.searchsorted(now,side='right')-1
        if w<59 or j<100 or now-dt[j]>TD(days=6) or now-wt[w]>TD(days=12):continue
        if not side*a['w'][w]>0:continue
        dleg=daily_leg(a,j,side,dk)
        if dleg is None:continue
        start,prior,cur=dleg
        if idx[k]<=dt[start-1]:continue
        b=hp[u-1][1][2]
        abc=False
        if u>=3:
            origin,A,B,C=[side*x[1][2] for x in hp[u-3:u+1]]
            abc=bool(origin>B>A and C<=A)
        t=a['ii'].searchsorted(now,side='right')-1
        ok2=t>=100 and now-a['ii'][t]<=TD(hours=4)
        quick=bool(ok2 and side*a['h2'][t]>0)
        result.append(dict(side=side,bar=i,signaltime=now,dtime=dt[j],wtime=wt[w],
            weekly=a['w'][w],daily=a['d'][j],daily_norm=side*a['d'][j]/a['da'][j],
            daily_turn=bool(side*a['dh'][j]>0),daily_old=prior,daily_now=cur,
            correction=dt[start],old_time=idx[k0],new_time=idx[k],p0=p0,p1=level,
            m0=m0,m1=a['h'][k],hidden=bool(side*(a['h'][k]-m0)<0),
            h4=a['h'][i],abc=abc,h2_available=bool(ok2),h2_turn=quick,
            h2_zero=bool(ok2 and side*a['m2'][t]>0),
            ordered=bool(side*(a['fast'][i]-a['mid'][i])>0 and side*(a['mid'][i]-a['slow'][i])>0),
            breakout=b))
    return result

def confirmation(a,event):
    i=event['bar'];side=event['side']
    for j in range(i+1,min(i+LIMIT+1,len(a['idx']))):
        bad=a['low'][j] if side==1 else a['high'][j]
        if side*(bad-event['p1'])<=0:return None
        w=a['wt'].searchsorted(a['idx'][j],side='right')-1
        if side*a['w'][w]<=0:return None
        if side*a['h'][j]>0 and side*(a['c'][j]-event['breakout'])>0:return j
    return None

def fill(arr,idx,i,side,atr):
    if i+LIMIT>=len(arr):return dict(status='incomplete')
    # The first available bar after the signal opens the hypothetical position.
    # Require the entire horizon even for early exits to avoid end censoring.
    o=arr[i+1,0];risk=1.5*atr
    stop=o-side*risk;target=o+side*2*risk
    if not np.isfinite(risk) or min(risk,stop,target,o)<=0:return dict(status='invalid')
    for j in range(i+1,i+LIMIT+1):
        op,hi,lo,cl=arr[j]
        if side*(op-stop)<=0:px=op;reason='gap_stop';break
        if side*(op-target)>=0:px=target;reason='gap_target';break
        bad,good=(lo,hi) if side==1 else (hi,lo)
        if side*(bad-stop)<=0:px=stop;reason='stop';break
        if side*(good-target)>=0:px=target;reason='target';break
    else:px=cl;reason='timeout'
    gross=side*100*(px/o-1)
    return dict(status='closed',entry=o,stop=stop,target=target,exit=px,reason=reason,
        exitbar=j,exit_close=idx[j],gross=gross,net=gross-COST,
        risk_pct=100*risk/o,rnet=(gross-COST)/(100*risk/o),
        fixed20=100*side*(arr[i+LIMIT,3]/o-1)-COST)

def study(d,f,two,t,m,sessions):
    a=prepare(d,f,two,sessions);idx=f.index
    arr=f[['Open','High','Low','Close']].to_numpy(float)
    obs=detect(a);rows=[]
    for ev in obs:
        s=ev['side'];i=ev['bar'];j=a['dt'].searchsorted(idx[i],side='right')-1
        z=dict(ticker=t,market=m,**ev)
        if j+10<len(d) and a['dt'][j+10]<=END and s*a['d'][j]<0:
            z['zero10']=int(np.any(s*a['d'][j+1:j+11]>0))
        for mode,at in [('early',i),('break',confirmation(a,ev))]:
            if at is None:continue
            row=dict(**z,mode=mode,decision=idx[at],decision_bar=at,
                     **fill(arr,idx,at,s,a['atr'][at]))
            rows.append(row)
    return rows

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
            raw=h4.yf.download(t,start=START.tz_localize('UTC').to_pydatetime(),end=end.to_pydatetime(),
               interval='1h',auto_adjust=True,progress=False,threads=False,timeout=25,prepost=False)
            f4=h4.aggregate(raw.copy(),m,end,sessions.get(m))
            f2=aggregate_h2(raw.copy(),m,end,sessions.get(m))
            if min(len(f4),len(f2))<250 or len(d)<300:raise ValueError('short history')
            if END-min(f4.index[-1],f2.index[-1],d.index[-1])>TD(days=7):raise ValueError('stale')
            if m in h4.EQUITY:
                d=d[~((d.Volume==0)&(d.High==d.Low))]
            xx=study(d,f4,f2,t,m,sessions.get(m))
            rows.extend(xx)
            cover.append(dict(ticker=t,market=m,status='ok',bars4=len(f4),bars2=len(f2),
                  first=f4.index[100],last=f4.index[-1],events=len(xx)))
        except Exception as exc:
            if len(cover)<3:print('SKIP',t,type(exc).__name__,str(exc)[:130])
            cover.append(dict(ticker=t,market=m,status='error',reason=str(exc)[:120]))
        if i%20==0:print('PROGRESS',part,i,len(rows),flush=True)
    DIR.mkdir(exist_ok=True)
    pd.DataFrame(cover).to_csv(DIR/f'cov_{part}.csv.gz',index=False)
    assert rows
    result=pd.DataFrame(rows)
    result.to_csv(DIR/f'events_{part}.csv.gz',index=False,float_format='%.13g')
    print('SHARD',part,len(rows),len(items),int(result.hidden.sum()))
if __name__=='__main__':scan(int(sys.argv[1]))
