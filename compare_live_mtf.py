"""One-off research only, no production or messaging writes.
A: v2 Elliott (unchanged local exits) + standalone hooks (prior paper exits).
B: A only during a live same-side H2/hidden H4 setup after EMA breakout.
C: A plus independent H4 breakouts, new exits only on this new route.
Controls: B without breakout, C with legacy exits on new events, C with
replacement exits on all H4 alerts, and C with replacement exits on all TFs.
Full horizon required. Decision time in naive UTC; next bar open, 30bp total.
"""
import json,sys
from pathlib import Path
import numpy as np
import pandas as pd
import official_h4 as h4
import hidden_divergence_research as hd
import h2_warning_study as h2
import h2_exit_replay as ex
N=16
END=hd.END
UTC=END.tz_localize('UTC')
OUT=Path('comparison_parts')
NEW=(2.,3.,False,'ema21')
DAY=pd.Timedelta(days=1)
assert h4.VERSION=='elliott-ema-macd-v2.0.0' and h4.base.FREEZE<hd.START
def state(a):
    # Mark only the bars when a warning is actually known and still valid.
    # No backwards marking of a future breakout. New signal only on first break.
    n=len(a['idx']);zero=np.zeros(n,dtype='i1')
    active=np.full((2,n),-1,dtype=int);confirmed=active.copy()
    triggers={};warnings=[]
    for e in hd.detect(a):
        if not (e['hidden'] and e['daily_norm']<0 and e['h2_zero']):continue
        i=e['bar'];s=e['side'];slot=int(s>0)
        b=h2.entries(a,e,i,zero,zero).get('ema')
        warnings.append((i,s,b))
        if b is not None:triggers[b,s]=i
        for j in range(i,min(i+21,n)):
            if j>i and not h2.preserved(a,e,j):break
            active[slot,j]=i
            if b is not None and j>=b:confirmed[slot,j]=b
    return active,confirmed,triggers,warnings
def feature(a,f,s,tm):
    i=a['idx'].searchsorted(tm,side='right')-1
    if i<0 or tm-a['idx'][i]>pd.Timedelta(days=4):return None
    k=f[int(s>0),i]
    if k<0:return None
    w=a['wt'].searchsorted(tm,side='right')-1
    if w<0 or s*a['w'][w]<=0:return None
    return a['idx'][k]
def policy(z,arr,i,s,atr,mode):
    # No comparisons outside the common 20-bar holding window.
    entry=arr[i+1,0];risk=mode[0]*atr
    if min(entry,risk,entry-s*risk)<=0 or not np.isfinite(risk):return None
    if mode==ex.BASE and entry+s*mode[1]*risk<=0:return None
    path=s*100*(arr[i:i+21,:]/entry-1)
    if s<0:path[:,[1,2]]=path[:,[2,1]]
    dist=s*100*(arr[i:i+21,3]-z.e21.to_numpy()[i:i+21])/entry
    path=np.column_stack([path,s*z['hist'].to_numpy()[i:i+21],dist])
    return ex.simulate(path,s,100*atr/entry,mode)
def series(tf,f,clock,refs,t,m,a,signal,begin):
    active,conf,trig,_=signal
    arr=f[['Open','High','Low','Close']].to_numpy(float);z=hd.averages(f)
    hook=h2.hooks(z)
    events=[(j,int(hook[j]),'hook',None) for j in np.flatnonzero(hook) if j>=42]
    if tf!='1W':
        trades,_=h4.compute(f,t,m,refs)
        for q in trades:
            if q['status']=='skipped_overlap':continue
            i=f.index.get_loc(pd.Timestamp(q['signal_date']))
            if i>=249:events.append((i,1 if q['direction']=='LONG' else -1,'elliott',q))
    if tf=='H4':
        events.extend((j,s,'mtf',None) for j,s in trig)
    out=[]
    for i,s,key,q in events:
        tm=clock[i]
        if tm<begin or tm>=END:continue
        look=int(h4.CONFIG['markets'][m]['rule']['exit'].split('_')[1]) if q else 20
        row=dict(ticker=t,market=m,tf=tf,side=s,route=key,decision=tm,
                 warning=feature(a,active,s,tm),confirmation=feature(a,conf,s,tm),
                 horizon=look)
        if i+look>=len(f) or clock[i+look]>END:
            out.append(dict(**row,status='edge'));continue
        if q and q['status']!='closed':
            assert q['status']=='cancelled_gap_or_risk',q['status']
            out.append(dict(**row,status='risk'));continue
        if q:
            risk=s*100*(1-q['stop']/arr[i+1,0])
            assert risk>0
            exitj=f.index.get_loc(pd.Timestamp(q['exit_date']))
            base=dict(held=exitj-i,net=q['net_pct'],risk=risk,reason='official')
        else:
            base=policy(z,arr,i,s,z.atr.iloc[i],ex.BASE)
            if base is None:
                out.append(dict(**row,status='risk'));continue
        alt=policy(z,arr,i,s,z.atr.iloc[i],NEW)
        if key=='mtf':
            assert tf=='H4' and row['confirmation']==tm
            assert np.isclose(base['net'],hd.fill(arr,f.index,i,s,z.atr.iloc[i])['net'])
        row.update(status='ok',next_close=clock[i+1],exit=clock[i+base['held']],
                   net=base['net'],risk=base['risk'],reason=base['reason'])
        if alt is not None:
            row.update(alt_exit=clock[i+alt['held']],alt_net=alt['net'],alt_risk=alt['risk'],
                       alt_reason=alt['reason'],unreachable=alt['unreachable'])
        out.append(row)
    return out
def compare(d,f,two,t,m,sessions,rd,rf):
    a=hd.prepare(d,f,two,sessions)
    st=state(a)
    w=d.resample('W-SUN').agg(dict(Open='first',High='max',Low='min',Close='last')).dropna()
    w=w[w.index+DAY<=END]
    if len(w)<=60:raise ValueError('short weeks')
    begin=max(f.index[100],two.index[100],a['dt'][100],w.index[59]+DAY,hd.START)
    rows=[]
    for tf,g,times,refs in [('1D',d,a['dt'],rd),('1W',w,w.index+DAY,{}),('H4',f,f.index,rf)]:
        rows.extend(series(tf,g,times,refs,t,m,a,st,begin))
    return rows,dict(begin=begin,days=len(d),weeks=len(w),bars=len(f),warnings=len(st[3]),breakouts=len(st[2]))
def day(t):
    f=h4.base.legacy.download(t,str(END.date()))
    if len(f)<300:raise ValueError('short daily data')
    f=f.loc[f.index<END].copy();f.Volume=f.Volume.fillna(0.)
    return f
def scan(part):
    u=json.loads(h4.UNIVERSE.read_text());assert len(u)==len(set(q['ticker'] for q in u))==1669
    pool=u[part::N];sessions={m:h4.schedule(m,UTC) for m in set(q['market'] for q in pool) if m in h4.EQUITY}
    rd={};rf={}
    if 'Greek Stocks' in sessions:
        for tick,m in [('^ATG','Greek Stocks'),('GREK','US ETFs')]:
            try:
                ref=h4.download(tick,m,UTC,sessions.get(m));dayref=day(tick)
                if len(ref)>=250:
                    rf['greek']=ref.Close;rd['greek']=dayref.Close
                    print('REF',tick);break
            except Exception:pass
    rows=[];cov=[]
    for j,obj in enumerate(pool,1):
        m,t=obj['market'],obj['ticker'];ss=sessions.get(m)
        try:
            if m=='Greek Stocks' and not rd:raise ValueError('no Greek reference')
            d=day(t)
            raw=h4.yf.download(t,start=hd.START.tz_localize('UTC').to_pydatetime(),end=UTC.to_pydatetime(),
               interval='1h',auto_adjust=True,progress=False,threads=False,timeout=25,prepost=False)
            f=h4.aggregate(raw.copy(),m,UTC,ss)
            two=hd.aggregate_h2(raw.copy(),m,UTC,ss)
            if min(len(f),len(two))<250:raise ValueError('short intraday data')
            if END-min(f.index[-1],two.index[-1],d.index[-1])>7*DAY:raise ValueError('stale')
            records,detail=compare(d,f,two,t,m,ss,rd,rf)
            rows.extend(records)
            cov.append(dict(ticker=t,market=m,status='ok',records=len(records),**detail))
        except AssertionError:raise
        except Exception as exc:
            if j<=5 or not isinstance(exc,ValueError):print('EXCLUDED',t,type(exc).__name__,str(exc)[:120])
            cov.append(dict(ticker=t,market=m,status='excluded',reason=type(exc).__name__+': '+str(exc)[:85]))
        if j%20==0:print('PROGRESS',part,j,len(rows))
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(cov).to_csv(OUT/f'cov_{part}.csv.gz',index=False)
    assert rows
    pd.DataFrame(rows).to_csv(OUT/f'events_{part}.csv.gz',index=False,float_format='%.13g')
    print('SHARD',part,len(cov),sum(r['status']=='ok' for r in cov),len(rows))
def test():
    from check_hidden_divergence import samples
    d,f,u=samples()
    for market in h4.CONFIG['markets']:
        g=d.assign(Volume=99.);q=f.assign(Volume=99.)
        r,b=compare(g,q,u,'TEST',market,None,{'greek':g.Close},{'greek':q.Close})
        assert all(x['confirmation'] is None or x['confirmation']<=x['decision'] for x in r)
        assert any(x['status']=='ok' for x in r)
    ex.check()
    print('TEST OK')
if __name__=='__main__':
    if sys.argv[1]=='test':test()
    else:scan(int(sys.argv[1]))
