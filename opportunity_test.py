"""One-shot, standalone MACD hook research. No alerts, broker or live policy changes.
Predeclared comparisons, no parameter selection on the test sample.
"""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf
import official_h4 as h4
from wave3_research import averages

END=pd.Timestamp('2026-12-12')
START=pd.Timestamp('2021-12-12')
SPLIT=pd.Timestamp('2025-12-12')
ENDUTC=END.tz_localize('UTC')
H4START=END-pd.Timedelta(days=720)
N=18
UNIVERSE=Path('official_universe.json')
OUT=Path('hook_parts')
COLS=['Open','High','Low','Close','Volume']
from opportunity_hook import detect,latest
ARMS=('all_events','one_position')
KEYS=['tf','market','ticker','arm','side','date','period','status','exit_date','gross_pct','net_pct','net_r','exit_reason']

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
            if arm=='one_position' and i<=until:row['status']='overlap';rows.append(row);continue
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
                g=averages(f);side=detect(g);masks={(arm,v):side==v for arm in ARMS for v in (1,-1)}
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
    f=pd.concat([pd.read_csv(OUT/f'trades-{i}.csv.gz') for i in range(N)],ignore_index=True)
    cov=pd.concat([pd.read_csv(OUT/f'coverage-{i}.csv') for i in range(N)],ignore_index=True)
    assert len(cov)==1669*3 and not cov.duplicated(['tf','ticker']).any()
    assert not f.duplicated(['tf','ticker','date','arm']).any()
    key=['tf','ticker','side','date']
    a=f[f.arm=='all_events'].copy()
    b=f[f.arm=='one_position']
    a=a.merge(b[key+['status']].rename(columns={'status':'parallel_status'}),on=key,validate='one_to_one')
    assert len(a)==len(b) and len(a)*2==len(f)
    out=Path('hook_results');out.mkdir(exist_ok=True)
    a.to_csv(out/'all_hooks.csv',index=False)
    cov.to_csv(out/'coverage.csv',index=False)
    rows=[]
    for tf,g in a.groupby('tf'):
        for label,z in [('all',g),('one',b[b.tf==tf]),('overlap',g[g.parallel_status=='overlap']),('recent',g[g.period=='holdout'])]:
            for m in ['ALL',*sorted(cov.market.unique())]:
                for side in ('ALL','LONG','SHORT'):
                    v=z if m=='ALL' else z[z.market==m]
                    if side!='ALL':v=v[v.side==side]
                    rows.append(dict(tf=tf,group=label,market=m,side=side,**metrics(v)))
    pd.DataFrame(rows).to_csv(out/'metrics.csv',index=False)
    cols=['detected','closed','wins','win_pct','mean_pct','pf','unclosed','invalid']
    summary={'coverage':cov[cov.status=='ok'].groupby('tf').size().to_dict(),'cols':cols,'data':{
        '|'.join([x['tf'],x['group'],x['market'],x['side']]):[x[k] for k in cols] for x in rows if
        (x['market']=='ALL' and x['side']=='ALL') or (x['group']=='all' and (x['side']=='ALL' or x['market']=='ALL'))}}
    print('OPPORTUNITY='+json.dumps(summary,allow_nan=False),flush=True)
    (out/'summary.json').write_text(json.dumps(summary,indent=2))
    assert len(summary['coverage'])==3 and min(summary['coverage'].values())>800

def selftest():
    import macd_hook_backtest as prior
    prior.selftest()
    rng=np.random.default_rng(433)
    c=100+np.cumsum(rng.normal(0,.1,12000))
    f=pd.DataFrame(dict(Open=c,High=c+.1,Low=c-.1,Close=c,Volume=10.),index=pd.date_range('2020-01-01',periods=len(c),freq='4h'))
    d=averages(f);q=detect(d);z=prior.hooks(d['hist'],d.macd,d.atr)
    assert np.count_nonzero(q)>0
    for v in (1,-1):assert np.array_equal(q==v,z['approach_slow',v])
    for i in np.flatnonzero(q):assert latest(d.iloc[:i+1])==('LONG' if q[i]>0 else 'SHORT')
    mask={(a,v):np.zeros(len(f),bool) for a in ARMS for v in (1,-1)}
    for arm in ARMS:mask[arm,1][6000:6002]=True
    rows=simulate(f,'1D','test','test',mask,np.ones(len(f)))
    assert [r['status'] for r in rows]==['closed','closed','closed','overlap']
    print('OPPORTUNITY_TEST_OK')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode');p.add_argument('--shard',type=int);a=p.parse_args()
    if a.mode=='scan':scan_part(a.shard)
    elif a.mode=='selftest':selftest()
    else:aggregate()
