"""Research only: frozen production baseline vs two alternative hook entry routes.
No production configuration, Telegram or broker changes.
"""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_research as w
import wave3_champion_paper as base
import wave3_asset_profiles as profiles
import wave3_subwaves as sub
import champion_macd_addon as addon
import champion_macd_paper as paper
import macd_hook_backtest as h
import official_h4 as h4

START=h.START;END=h.END;SPLIT=h.SPLIT;N=18
base.FREEZE=START-pd.Timedelta(days=1)
CFG=json.loads(Path('champion_macd_policy.json').read_text())
ARMS=('baseline','structure_or_hook','independent_or_hook')
OUT=Path('hook_combined_parts')
COLUMNS=['tf','market','ticker','arm','source','side','date','status','exit_date','net_pct','net_r','entry_index','exit_index']

def original(f,t,m,refs,policy):
    g=base.candidate_signals(f,t,m,policy['rule'],refs).reset_index(drop=True)
    if g.empty:return g
    q=pd.DataFrame(addon.indicators(f,g))
    if len(q)!=len(g) or q.idx.duplicated().any():raise ValueError('MACD geometry mismatch')
    g=g.join(q.set_index('idx'));return g[g[policy['gate']]].copy()

def structural(f,t,m,refs,rule,mask,d,snap):
    # Mirror production feature flags. The hook replaces only entry trigger and
    # MACD gate for the alternative route; structural/market filters remain intact.
    weekly=w.higher(f,'weekly');monthly=w.higher(f,'monthly')
    c=f.Close.to_numpy();flags=rule['filters'];extra=set(flags)&set(profiles.MARKETS[m])
    profile=profiles.feature_frame(f,m,t,refs) if extra else None
    seen=set();rows=[]
    indices=np.flatnonzero(mask[1]|mask[-1])
    for i in indices:
        st=snap[i]
        if not st or i<200 or f.index[i]<=base.FREEZE:continue
        z,a,b,sign,ratio,ia,known=st;side='LONG' if sign==1 else 'SHORT'
        if not mask[sign][i] or rule['side'] not in ('both',side):continue
        atr=d.atr.iloc[i]
        if i-known>15 or sign*(c[i]-b[2])<=0 or not np.isfinite(atr) or atr<=0:continue
        key=(z[1],a[1],b[1])
        if key in seen:continue
        seen.add(key)
        v=lambda k,j=i:d[k].iloc[j]
        vals=dict(monthly=monthly[side].iloc[i],weekly=weekly[side].iloc[i],weekly_wave=weekly[side+'_wave'].iloc[i],
             ema_order=sign*(v('e8')-v('e21'))>0 and sign*(v('e21')-v('e50'))>0,
             ema50_200=sign*(v('e50')-v('e200'))>0 and sign*v('slope200')>0,
             convergence=v('convergence'),macd_turn=sign*(v('hist')-v('hist',i-1))>0,
             macd_div=sign*(b[2]-z[2])>0 and sign*(v('macd',b[1])-v('macd',z[1]))<0,
             fib_deep=.5<=ratio<=.786,volume=v('volume'),relative=False,h4=False,
             impulse_strong=ia>=4,near_entry=sign*(c[i]-b[2])<=2*atr)
        vals={k:bool(x) if pd.notna(x) else False for k,x in vals.items()}
        if profile is not None:vals.update({k:bool(profile[k+'_'+side].iloc[i]) for k in extra})
        if any(k in vals and not vals[k] for k in flags):continue
        stop=b[2]-sign*.15*atr
        rows.append(dict(ticker=t,market=m,date=f.index[i],direction=side,span=rule['span'],entry='hook',
                         bar=i,origin=z[2],wave1=a[2],wave2=b[2],ratio=ratio,risk_pct=sign*(c[i]-stop)/c[i],stop=stop,**vals))
    if not rows:return pd.DataFrame()
    g=pd.DataFrame(rows)
    if set(flags)&set(sub.NEW) or any(k.startswith('score_') for k in flags):
        g=g.merge(sub.nested(f,g),on=['ticker','date','span','entry'],how='inner',validate='one_to_one')
        for k in flags:
            if k.startswith('score_'):g[k]=g.quality>=int(k.split('_')[1])
    if not set(flags)<=set(g.columns):raise ValueError('unsupported flags '+str(set(flags)-set(g.columns)))
    return g[g[flags].all(axis=1)] if flags else g

def candidates(g,snap,source):
    result=[]
    for r in g.itertuples():
        st=snap[r.bar]
        if st is None:raise ValueError('candidate lacks structure')
        z,a,b,sgn,*_=st
        assert sgn==(1 if r.direction=='LONG' else -1)
        result.append(dict(i=int(r.bar),s=sgn,source=source,stop=float(r.stop),geometry=(z[1],a[1],b[1],sgn)))
    return result

def replay(f,tf,m,t,arm,events,rule,atr):
    """Single position per ticker per arm. Same-bar original signal gets priority.
    One valid structural entry per wave; an invalid or skipped alternative doesn't
    suppress a later normal entry. Standalone hook uses its previously tested
    ATR/2R/20 bars trade rule. No lookahead; next open, stop-first ambiguity.
    """
    arr=f[['Open','High','Low','Close']].to_numpy(float);dates=f.index
    rr=float(rule['exit'].split('_')[0][1:]);start=START if tf=='1D' else h.H4START
    order=sorted(events,key=lambda x:(x['i'],x['source']!='original'))
    until=-1;seen=set();rows=[];at_bar=None
    for q in order:
        i=q['i'];s=q['s'];source=q['source']
        if dates[i]<start or dates[i]>=END:continue
        row=dict(tf=tf,market=m,ticker=t,arm=arm,source=source,side='LONG' if s==1 else 'SHORT',
                 date=str(dates[i]),status='pending')
        if i==at_bar:row['status']='duplicate_bar';rows.append(row);continue
        if q.get('geometry') is not None and q['geometry'] in seen:
            row['status']='duplicate_wave';rows.append(row);continue
        if i<=until:row['status']='overlap';rows.append(row);continue
        if i+1>=len(arr):rows.append(row);continue
        e=i+1;px=arr[e,0]
        if source=='independent_hook':
            risk=1.5*atr[i];stop=px-s*risk;target=px+s*2*risk
            if not np.isfinite([px,risk,stop,target]).all() or min(px,risk,stop,target)<=0:
                row['status']='invalid';rows.append(row);continue
            outpx=None;j_end=min(e+20,len(arr))
            for j in range(e,j_end):
                op,hi,lo,cl=arr[j]
                if s*(op-stop)<=0:outpx=op;break
                if s*(op-target)>=0:outpx=target;break
                if s*((lo if s==1 else hi)-stop)<=0:outpx=stop;break
                if s*((hi if s==1 else lo)-target)>=0:outpx=target;break
            if outpx is None and j_end-e==20:j=j_end-1;outpx=arr[j,3]
            if outpx is None:j=-1;net=None
            else:net=100*s*(outpx/px-1)-.30
        else:
            stop=q['stop'];risk=s*(px-stop);target=px+s*rr*risk
            if not np.isfinite([px,risk,stop,target]).all() or min(px,risk,stop,target)<=0 or not .003<=risk/px<=.20:
                row['status']='invalid';rows.append(row);continue
            _,res=w.outcomes(arr,i,s,stop);j=res[rule['exit']+'_end']
            net=100*(res[rule['exit']]-(.003-w.COST)) if j>=0 else None
        at_bar=i
        if q.get('geometry') is not None:seen.add(q['geometry'])
        row['entry_index']=e
        if j<0:until=len(arr)-1;row['status']='open'
        else:
            assert np.isfinite(net)
            until=j;row.update(status='closed',exit_date=str(dates[j]),net_pct=net,net_r=net/(100*risk/px),exit_index=j)
        rows.append(row)
    return rows

def analyze(f,tf,t,m,refs):
    policy=CFG['markets'][m];rule=policy['rule'];d=w.averages(f)
    masks=h.hooks(d['hist'],d['macd'],d.atr)
    mask={s:masks['approach_slow',s] for s in (1,-1)}
    snap=list(w.structure(f,rule['span']))
    g=original(f,t,m,refs,policy);orig=candidates(g,snap,'original')
    alt=structural(f,t,m,refs,rule,mask,d,snap)
    structure=candidates(alt,snap,'structure_hook')
    # Independent detection stays independent: both directions; no Elliott or EMA prerequisite.
    standalone=[dict(i=int(i),s=s,source='independent_hook',geometry=None)
                for s in (1,-1) for i in np.flatnonzero(mask[s])]
    events={'baseline':orig,'structure_or_hook':orig+structure,'independent_or_hook':orig+standalone}
    rows=[]
    for arm,ev in events.items():rows.extend(replay(f,tf,m,t,arm,ev,rule,d.atr.to_numpy(float)))
    return rows

def scan(index):
    u=json.loads(Path('official_universe.json').read_text());assert len(u)==1669 and len(set(x['ticker'] for x in u))==1669
    items=u[index::N];now=END.tz_localize('UTC')
    sessions={m:h4.schedule(m,now) for m in set(x['market'] for x in items) if m in h4.EQUITY}
    refs={'1D':{},'H4':{}}
    if 'Greek Stocks' in sessions:
        for tf in refs:
            for t,m in [('^ATG','Greek Stocks'),('GREK','US ETFs')]:
                try:
                    f=base.legacy.download(t,str(END.date())) if tf=='1D' else h4.download(t,m,now,sessions.get(m))
                    if len(f)>=250 and END-f.index[-1]<=pd.Timedelta(days=7):
                        refs[tf]['greek']=f.Close;break
                except Exception:pass
    rows=[];coverage=[]
    for num,item in enumerate(items,1):
        t,m=item['ticker'],item['market']
        for tf in ('1D','H4'):
            try:
                if m=='Greek Stocks' and 'greek' not in refs[tf]:raise ValueError('Greek market reference unavailable')
                f=base.legacy.download(t,str(END.date())) if tf=='1D' else h4.download(t,m,now,sessions.get(m))
                if len(f)<250:raise ValueError('insufficient bars')
                if END-f.index[-1]>pd.Timedelta(days=7):raise ValueError('stale history')
                rows.extend(analyze(f,tf,t,m,refs[tf]))
                coverage.append(dict(tf=tf,market=m,ticker=t,status='ok',bars=len(f),first=str(f.index[0]),last=str(f.index[-1])))
            except Exception as e:coverage.append(dict(tf=tf,market=m,ticker=t,status='error',error=repr(e)[:200]))
        if num%15==0:print('COMBINED_PROGRESS',index,num,len(items),flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(rows,columns=COLUMNS).to_csv(OUT/f'trades-{index}.csv.gz',compression='gzip',index=False)
    pd.DataFrame(coverage).to_csv(OUT/f'coverage-{index}.csv',index=False)
    print('COMBINED_SHARD',index,len(rows),sum(x['status']=='ok' for x in coverage),len(coverage),flush=True)

def metrics(g):
    f=g[g.status=='closed'];r=f.net_pct.to_numpy(float);n=len(r);wins=int((r>0).sum())
    loss=-r[r<0].sum()
    return dict(detected=len(g),n=n,wins=wins,win_pct=round(100*wins/n,2) if n else None,
                mean_pct=round(float(r.mean()),4) if n else None,
                pf=round(float(r[r>0].sum()/loss),3) if loss>0 else None,
                mean_r=round(float(f.net_r.mean()),4) if n else None,
                original_closed=int((f.source=='original').sum()),hook_closed=int((f.source!='original').sum()),
                skipped=int(g.status.isin(['overlap','duplicate_bar','duplicate_wave']).sum()))

def merge():
    f=pd.concat([pd.read_csv(OUT/f'trades-{i}.csv.gz') for i in range(N)],ignore_index=True)
    cov=pd.concat([pd.read_csv(OUT/f'coverage-{i}.csv') for i in range(N)],ignore_index=True)
    assert len(cov)==1669*2 and not cov.duplicated(['tf','ticker']).any()
    f.date=pd.to_datetime(f.date,format='mixed');f.exit_date=pd.to_datetime(f.exit_date,format='mixed',errors='coerce')
    coverage={tf:{m:[int(len(g)),int((g.status=='ok').sum())] for m,g in q.groupby('market')} for tf,q in cov.groupby('tf')}
    assert all(sum(v[1] for v in c.values())>=.5*1669 for c in coverage.values()),coverage
    rows=[];by_source=[]
    for period,d in [('all',f),('earlier',f[(f.date<SPLIT)&((f.status!='closed')|(f.exit_date<SPLIT))]),('holdout',f[f.date>=SPLIT])]:
        for tf,z in d.groupby('tf'):
            for arm in ARMS:
                a=z[z.arm==arm]
                for market in ['ALL',*sorted(CFG['markets'])]:
                    b=a if market=='ALL' else a[a.market==market]
                    rows.append(dict(tf=tf,period=period,arm=arm,market=market,**metrics(b)))
                    if market=='ALL':
                        for source in ('original','structure_hook','independent_hook'):
                            by_source.append(dict(tf=tf,period=period,arm=arm,source=source,**metrics(b[b.source==source])))
    p=Path('hook_combined_results');p.mkdir(exist_ok=True)
    f.to_csv(p/'trades.csv.gz',compression='gzip',index=False);cov.to_csv(p/'coverage.csv',index=False)
    pd.DataFrame(rows).to_csv(p/'metrics.csv',index=False);pd.DataFrame(by_source).to_csv(p/'sources.csv',index=False)
    report=dict(coverage=coverage,results=rows,by_source=by_source,rule='strict no-cross decelerating hook; original production rules unchanged',start=str(START.date()),h4_start=str(h.H4START.date()),end_exclusive=str(END.date()),holdout_start=str(SPLIT.date()))
    (p/'report.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    cols=['n','wins','win_pct','mean_pct','pf','mean_r','original_closed','hook_closed']
    compact={f"{x['tf']}|{x['period']}|{x['arm']}|{x['market']}":[x[k] for k in cols] for x in rows if x['market']=='ALL' or x['period']=='all'}
    print('COMBINED_REPORT='+json.dumps(dict(columns=cols,coverage=coverage,metrics=compact),separators=(',',':'),allow_nan=False),flush=True)
    print('COMBINED_SOURCES='+json.dumps({f"{x['tf']}|{x['period']}|{x['arm']}|{x['source']}":[x[k] for k in cols] for x in by_source if x['n']},separators=(',',':'),allow_nan=False),flush=True)
    err=cov[cov.status!='ok'];print('COMBINED_ERRORS='+str(err.error.value_counts().head(10).to_dict()),flush=True)

def selftest():
    h.selftest()
    rng=np.random.default_rng(42);n=1400;i=np.arange(n)
    c=100+8*np.sin(i/17)+3*np.sin(i/4)+np.cumsum(rng.normal(0,.35,n))
    f=pd.DataFrame(dict(Open=c,High=c+1,Low=c-1,Close=c,Volume=100000.),index=pd.date_range('2020-01-01',periods=n))
    for m,policy in CFG['markets'].items():
        d=w.averages(f);snap=list(w.structure(f,policy['rule']['span']));refs={'greek':f.Close}
        g=original(f,'TEST',m,refs,policy);orig=candidates(g,snap,'original')
        if len(g):
            before=paper.simulate(f,g,policy['rule'])
            after=replay(f,'1D',m,'TEST','baseline',orig,policy['rule'],d.atr.to_numpy(float))
            a=[x['net_pct'] for x in before if x['status']=='closed'];b=[x['net_pct'] for x in after if x['status']=='closed']
            assert np.allclose(a,b),m
        full=analyze(f,'1D','TEST',m,refs)
        assert all(q['arm'] in ARMS for q in full)
    # Explicit priority and no independent entry while original is open.
    f=pd.DataFrame(dict(Open=100.,High=104.,Low=99.,Close=103.,Volume=10.),index=pd.date_range('2025-01-01',periods=8))
    a=[dict(i=2,s=1,source='original',stop=98.,geometry=(0,1,2,1)),dict(i=2,s=1,source='independent_hook',geometry=None)]
    r=replay(f,'1D','US Stocks','TEST','independent_or_hook',a,{'exit':'r1.5_20'},np.ones(len(f)))
    assert r[0]['source']=='original' and r[0]['net_pct']>0 and r[1]['status']=='duplicate_bar'
    print('COMBINED_SELFTEST_OK',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('mode',choices=['selftest','scan','merge']);p.add_argument('--shard',type=int,default=0);a=p.parse_args()
    if a.mode=='selftest':selftest()
    elif a.mode=='scan':scan(a.shard)
    else:merge()
