"""One-shot, standalone MACD hook research. No alerts, broker or live policy changes.
Predeclared comparisons, no parameter selection on the test sample.
"""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf
from wave3_research import averages

END=pd.Timestamp('2026-12-10')
START=pd.Timestamp('2021-12-10')
SPLIT=pd.Timestamp('2025-12-10')
ENDUTC=END.tz_localize('UTC')
H4START=END-pd.Timedelta(days=720)
N=18
UNIVERSE=Path('official_universe.json')
OUT=Path('hook_parts')
COLS=['Open','High','Low','Close','Volume']
ARMS=('approach_slow','approach_any','approach_no_slow','brief_cross_slow','brief_cross_any','brief_cross_no_slow','ordinary_cross')
RULES=dict(macd=[12,26,9],approach_bars=3,peak_lookback=8,minimum_peak_atr=.15,
           maximum_gap_atr=.10,maximum_gap_fraction=.20,minimum_rebound_atr=.01,
           brief_cross_max_bars=2,stop_atr=1.5,target_r=2.0,max_hold_bars=20,
           cost_pct=.30,lower_cost_sensitivity_pct=.10,primary='approach_slow')
KEYS=['tf','market','ticker','arm','side','date','period','status','exit_date','gross_pct','net_pct','net_r','exit_reason']

def hooks(hist,macd,atr):
    """Return boolean arrays keyed by (arm, sign), using only information through each close.
    Relative closing speed slows when each of three successive raw gap reductions is smaller.
    The near-zero/peak/rebound tests use ATR at the pivot, not future normalization.
    """
    hist=np.asarray(hist,float);macd=np.asarray(macd,float);atr=np.asarray(atr,float)
    n=len(hist);out={}
    for sign in (1,-1):
        q=sign*hist;m=sign*macd
        mask={a:np.zeros(n,dtype=bool) for a in ARMS}
        def approach(p):
            if p<8 or not np.isfinite(atr[p]) or atr[p]<=0:return False,False,0.
            recent=q[p-8:p+1]
            if not np.isfinite(recent).all() or np.any(recent<=0):return False,False,0.
            peak=float(recent.max());gap=float(q[p]);a=atr[p]
            if peak<.15*a or gap>min(.10*a,.20*peak):return False,False,0.
            v=-np.diff(q[p-3:p+1]) # three positive reduction speeds
            if not np.all(v>0):return False,False,0.
            return True,bool(v[0]>v[1]>v[2]),min(.10*a,.20*peak)
        for i in range(9,n):
            if not np.isfinite(q[i]) or q[i]<=0:continue
            # Ordinary crossover control, with no near-touch/deceleration constraints.
            if np.isfinite(q[i-1]) and q[i-1]<=0:mask['ordinary_cross'][i]=True
            if not (np.isfinite(m[i-1:i+1]).all() and m[i]>m[i-1]):continue
            p=i-1
            yes,slow,cap=approach(p)
            if yes and q[i]-q[p]>=.01*atr[p]:
                mask['approach_any'][i]=True;mask['approach_slow'][i]=slow;mask['approach_no_slow'][i]=not slow
            # A 1–2-bar crossing is a separate hypothesis, not part of the primary type.
            for k in (1,2):
                p=i-k-1
                if p<8 or not np.all(q[p+1:i]<=0):continue
                yes,slow,cap=approach(p)
                if yes and np.min(q[p+1:i])>=-cap and q[i]>=.01*atr[p]:
                    mask['brief_cross_any'][i]=True;mask['brief_cross_slow'][i]=slow;mask['brief_cross_no_slow'][i]=not slow
                    break
        out.update({(a,sign):v for a,v in mask.items()})
    return out

def daily(t):
    f=yf.download(t,start='2019-01-01',end=str(END.date()),interval='1d',auto_adjust=True,progress=False,threads=False,timeout=25)
    if isinstance(f.columns,pd.MultiIndex):f.columns=f.columns.get_level_values(0)
    if f.empty:raise ValueError('empty daily')
    f=f[COLS].sort_index().copy()
    if f.index.tz is not None:f.index=f.index.tz_localize(None)
    f=f.loc[~f.index.duplicated(keep='last')];f=f[f.index<END]
    p=f[COLS[:4]];f=f.loc[np.isfinite(p).all(axis=1)&(p>0).all(axis=1)&(f.High>=f.Low)]
    if f.empty:raise ValueError('no valid daily OHLC')
    f.Volume=f.Volume.fillna(0)
    return f

def weekly(f):
    g=f.resample('W-SUN',closed='right',label='right').agg(dict(Open='first',High='max',Low='min',Close='last',Volume='sum')).dropna(subset=COLS[:4])
    return g[g.index<END.normalize()-pd.Timedelta(days=1)]

def period(date):return 'holdout' if date>=SPLIT else 'earlier'

def simulate(f,tf,market,ticker,masks,atr):
    """Log every detected hook, even when a hypothetical position is already open.
    Each arm is independently non-overlapping per symbol, both directions.
    Risk fixed at 1.5 ATR at signal; enter next bar open; stop first on ambiguity.
    End-of-sample positions are unclosed and excluded. Earlier trades crossing split
    are excluded from earlier performance but counted in all-period metrics.
    """
    o,hi,lo,c=f[COLS[:4]].to_numpy(float).T
    dates=f.index;start=H4START if tf=='H4' else START
    rows=[]
    for arm in ARMS:
        up=np.flatnonzero(masks[(arm,1)]);dn=np.flatnonzero(masks[(arm,-1)])
        signals=sorted([(i,1) for i in up]+[(i,-1) for i in dn])
        until=-1
        for i,s in signals:
            if dates[i]<start or dates[i]>=END:continue
            row=dict(tf=tf,market=market,ticker=ticker,arm=arm,side='LONG' if s==1 else 'SHORT',
                     date=str(dates[i]),period=period(dates[i]),status='detected')
            if i<=until:row['status']='overlap';rows.append(row);continue
            if i+1>=len(f):row['status']='pending';rows.append(row);continue
            e=i+1;entry=o[e];risk=1.5*atr[i];stop=entry-s*risk;target=entry+s*2*risk
            if not np.isfinite([entry,risk,stop,target]).all() or min(entry,risk,stop,target)<=0:
                row['status']='invalid';rows.append(row);continue
            j_end=min(e+20,len(f));px=None
            for j in range(e,j_end):
                # Gap at open has priority over intrabar prices. Conservative target fills.
                if s*(o[j]-stop)<=0:px=o[j];reason='stop_gap';break
                if s*(o[j]-target)>=0:px=target;reason='target_gap';break
                adverse=lo[j] if s==1 else hi[j];fav=hi[j] if s==1 else lo[j]
                if s*(adverse-stop)<=0:px=stop;reason='stop';break
                if s*(fav-target)>=0:px=target;reason='target';break
            if px is None and j_end-e==20:j=j_end-1;px=c[j];reason='timeout'
            if px is None:
                until=len(f)-1;row['status']='open';rows.append(row);continue
            until=j;gross=s*(px/entry-1)*100;net=gross-.30
            row.update(status='closed',exit_date=str(dates[j]),gross_pct=gross,net_pct=net,net_r=net/(100*risk/entry),exit_reason=reason)
            rows.append(row)
    return rows

def scan_part(index):
    import official_h4 as h4
    u=json.loads(UNIVERSE.read_text());assert len(u)==1669 and len(set(x['ticker'] for x in u))==1669
    items=u[index::N];session={m:h4.schedule(m,ENDUTC) for m in set(x['market'] for x in items) if m in h4.EQUITY}
    rows=[];cov=[]
    for j,item in enumerate(items,1):
        t,m=item['ticker'],item['market'];d=None;err=''
        try:d=daily(t)
        except Exception as e:err=str(e)[:180]
        for tf in ('1D','1W','H4'):
            try:
                if tf=='H4':f=h4.download(t,m,ENDUTC,session.get(m))
                else:
                    if d is None:raise ValueError(err)
                    f=d if tf=='1D' else weekly(d)
                minimum=250 if tf=='H4' else 100 if tf=='1D' else 60
                if len(f)<minimum:raise ValueError(f'only {len(f)} bars')
                if END-f.index[-1]>pd.Timedelta(days=14 if tf=='1W' else 7):raise ValueError('stale last bar')
                g=averages(f);masks=hooks(g['hist'],g['macd'],g['atr'])
                rows.extend(simulate(f,tf,m,t,masks,g.atr.to_numpy(float)))
                cov.append(dict(tf=tf,market=m,ticker=t,status='ok',bars=len(f),first=str(f.index[0]),last=str(f.index[-1])))
            except Exception as e:cov.append(dict(tf=tf,market=m,ticker=t,status='error',error=str(e)[:180]))
        if j%15==0:print('HOOK_PROGRESS',index,j,len(items),flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(rows,columns=KEYS).to_csv(OUT/f'trades-{index}.csv.gz',index=False,compression='gzip')
    pd.DataFrame(cov).to_csv(OUT/f'coverage-{index}.csv',index=False)
    print('HOOK_SHARD',index,len(rows),len(cov),flush=True)

def metrics(f):
    g=f[f.status=='closed'];r=g.net_pct.to_numpy(float);gross=g.gross_pct.to_numpy(float)
    wins=int((r>0).sum());n=len(r);loss=-r[r<0].sum()
    return dict(detected=len(f),closed=n,wins=wins,win_pct=round(100*wins/n,2) if n else None,
                mean_pct=round(float(r.mean()),4) if n else None,
                pf=round(float(r[r>0].sum()/loss),3) if loss>0 else None,
                mean_r=round(float(g.net_r.mean()),4) if n else None,
                win_pct_010=round(float(100*((gross-.10)>0).mean()),2) if n else None,
                mean_pct_010=round(float((gross-.10).mean()),4) if n else None,
                target=int(g.exit_reason.str.startswith('target').sum()),
                overlap=int((f.status=='overlap').sum()),unclosed=int(f.status.isin(['pending','open']).sum()),
                invalid=int((f.status=='invalid').sum()))

def aggregate():
    paths=[OUT/f'trades-{i}.csv.gz' for i in range(N)]
    if not all(p.exists() for p in paths):raise ValueError('missing shards')
    f=pd.concat([pd.read_csv(p) for p in paths],ignore_index=True)
    cov=pd.concat([pd.read_csv(OUT/f'coverage-{i}.csv') for i in range(N)],ignore_index=True)
    assert len(cov)==1669*3 and not cov.duplicated(['tf','ticker']).any()
    assert not f.duplicated(['tf','ticker','arm','date']).any()
    records=[]
    f['date']=pd.to_datetime(f.date,format='mixed');f['exit_date']=pd.to_datetime(f.exit_date,format='mixed',errors='coerce')
    # A position opened pre-split and exited post-split may not contribute to earlier-period P&L.
    earlier=f[(f.date<SPLIT)&((f.status!='closed')|(f.exit_date<SPLIT))]
    holdout=f[f.date>=SPLIT]
    for name,subset in [('all',f),('earlier',earlier),('holdout',holdout)]:
        for tf,z in subset.groupby('tf'):
            for arm in ARMS:
                a=z[z.arm==arm]
                for market in ['ALL',*sorted(cov.market.unique())]:
                    b=a if market=='ALL' else a[a.market==market]
                    for side in ('ALL','LONG','SHORT'):
                        c=b if side=='ALL' else b[b.side==side]
                        records.append(dict(period=name,tf=tf,arm=arm,market=market,side=side,**metrics(c)))
    out=Path('hook_results');out.mkdir(exist_ok=True)
    f.to_csv(out/'detections.csv.gz',index=False,compression='gzip');cov.to_csv(out/'coverage.csv',index=False)
    pd.DataFrame(records).to_csv(out/'metrics.csv',index=False)
    coverage={tf:{m:[int(len(g)),int((g.status=='ok').sum())] for m,g in q.groupby('market')}
              for tf,q in cov.groupby('tf')}
    report=dict(rules=RULES,start=str(START.date()),end_exclusive=str(END.date()),h4_start=str(H4START.date()),holdout_start=str(SPLIT.date()),coverage=coverage,results=records)
    (out/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    cols=['detected','closed','wins','win_pct','mean_pct','pf','mean_r','win_pct_010','mean_pct_010']
    compact={f"{x['tf']}|{x['arm']}|{x['period']}|{x['market']}|{x['side']}":[x[k] for k in cols]
             for x in records if (x['market']=='ALL' and x['side']=='ALL') or (x['arm']=='approach_slow' and x['side']=='ALL' and x['period'] in ('all','holdout'))}
    print('HOOK_REPORT='+json.dumps(dict(columns=cols,coverage=coverage,metrics=compact),separators=(',',':'),allow_nan=False),flush=True)
    # Side-specific and all-market stats are provided as compact separate audit lines.
    print('HOOK_SIDES='+json.dumps({f"{x['tf']}|{x['side']}|{x['period']}":[x[k] for k in cols] for x in records if x['arm']=='approach_slow' and x['market']=='ALL' and x['side']!='ALL'},separators=(',',':')),flush=True)

def selftest():
    hist=np.array([.45,.45,.45,.45,.45,.48,.25,.09,.03,.07,.16])
    a=np.ones(len(hist));m=np.arange(len(hist),dtype=float)
    z=hooks(hist,m,a)
    assert z['approach_slow',1][9] and not z['approach_slow',1][8]
    assert not z['brief_cross_slow',1].any()
    h=np.r_[hist[:9],-.02,.05,.10];z=hooks(h,np.arange(len(h)),np.ones(len(h)))
    assert z['brief_cross_slow',1][10] and not z['approach_slow',1].any()
    # Mirror symmetry and no future information.
    q=hooks(-h,-np.arange(len(h)),np.ones(len(h)))
    for k in ARMS:assert np.array_equal(z[k,1],q[k,-1])
    for cut in range(9,len(h)+1):
        b=hooks(h[:cut],np.arange(cut),np.ones(cut))
        for k in z:assert np.array_equal(b[k],z[k][:cut])
    # A non-decelerating approach stays a separate control.
    h=np.array([.5,.5,.5,.5,.5,.45,.35,.20,.02,.06])
    q=hooks(h,np.arange(len(h)),np.ones(len(h)));assert q['approach_any',1][-1] and not q['approach_slow',1][-1]
    # Explicit stop-first behavior on bars touching both thresholds.
    n=11;f=pd.DataFrame(dict(Open=100.,High=105.,Low=97.,Close=100.,Volume=10.),index=pd.date_range('2025-01-01',periods=n))
    m={(arm,sign):np.zeros(n,dtype=bool) for arm in ARMS for sign in (1,-1)}
    m['approach_slow',1][8]=True
    r=simulate(f,'1D','US Stocks','TEST',m,np.ones(n));assert r[0]['exit_reason']=='stop' and abs(r[0]['net_pct']+1.8)<1e-8
    print('HOOK_SELFTEST_OK',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['selftest','scan','aggregate']);p.add_argument('--shard',type=int,default=0);a=p.parse_args()
    if a.mode=='selftest':selftest()
    elif a.mode=='scan':scan_part(a.shard)
    else:aggregate()
