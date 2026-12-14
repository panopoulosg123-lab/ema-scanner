"""Research only. Frozen H2 warning / subsequent H4 confirmation study.
Same universe and independent ticker holdout over the same dates.
No broker, account, message delivery or production write paths.
"""
import hashlib,io,json,re,sys
from pathlib import Path
import numpy as np
import pandas as pd
import hidden_divergence_research as hd
from opportunity_hook import detect as hooks

N=18
OUT=Path('h2_parts')
POOL=Path('h2_pool.json')
END=hd.END
LOOK=hd.LIMIT
def digest(t):
    return hashlib.sha256(('H2-20261214-v1:'+t).encode()).hexdigest()

def select():
    import requests
    from scanner import NASDAQ_URLS
    org=json.loads(Path('official_universe.json').read_text())
    known={q['ticker'] for q in org}
    assert len(known)==len(org)==1669
    other={}
    for url,symbol,name,test in NASDAQ_URLS:
        try:
            r=requests.get(url,timeout=25,headers={'User-Agent':'Mozilla/5.0 Research'})
            r.raise_for_status()
            tab=pd.read_csv(io.StringIO(r.text),sep='|',dtype=str,on_bad_lines='skip').fillna('')
            assert {symbol,name,test,'ETF'}<=set(tab.columns)
            for rec in tab.to_dict('records'):
                t=rec[symbol].strip().replace('.','-')
                if t in known or t in other or rec[test]!='N' or not re.fullmatch('[A-Z]{1,5}(?:-[AB])?',t):continue
                nm=rec[name].lower()
                if re.search(r'\b(?:warrants?|units?|rights?|preferred|preference|depositary|debentures?|notes?|bonds?)\b',nm) and rec['ETF']!='Y':continue
                if rec['ETF']=='Y':m='US ETFs'
                elif rec['ETF']=='N' and any(x in nm for x in ('common stock','common shares','ordinary shares','capital stock')):m='US Stocks'
                else:continue
                other[t]=m
            print('directory',symbol,len(tab),len(other))
        except Exception as exc:print('DIRECTORY_UNAVAILABLE',symbol,str(exc)[:110])
    pool=[dict(ticker=o['ticker'],market=o['market'],sample='original') for o in org]
    for m,lim in [('US Stocks',1200),('US ETFs',400)]:
        names=sorted((t for t in other if other[t]==m),key=digest)[:lim]
        pool.extend(dict(ticker=t,market=m,sample='unseen') for t in names)
        print('UNSEEN',m,len(names))
    assert len(pool)==len(set(x['ticker'] for x in pool))
    POOL.write_text(json.dumps(pool,sort_keys=True))
    print('POOL',len(pool),hashlib.sha256(POOL.read_bytes()).hexdigest())

def scanner_signals(f,t,m,refs):
    import official_h4 as h4
    # official_scanner resets the paper freeze for historical replay.
    assert h4.base.FREEZE < hd.START
    records,_=h4.compute(f,t,m,refs)
    ell=np.zeros(len(f),dtype=np.int8)
    for rec in records:
        # A pending alert comes before the next open, even when that open
        # subsequently cancels the paper order. Never use future trade P&L.
        if rec['status']=='skipped_overlap':continue
        i=f.index.get_loc(pd.Timestamp(rec['signal_date']))
        if i>=249:ell[i]=1 if rec['direction']=='LONG' else -1
    return ell,hooks(hd.averages(f))

def h2state(a,j,s):
    tm=a['idx'][j]
    k=a['ii'].searchsorted(tm,side='right')-1
    if k<100 or tm-a['ii'][k]>pd.Timedelta(hours=4):return None
    return bool(s*a['m2'][k]>0)

def preserved(a,ev,j):
    s=ev['side']
    w=a['wt'].searchsorted(a['idx'][j],side='right')-1
    bad=a['low'][j] if s>0 else a['high'][j]
    return s*(bad-ev['p1'])>0 and w>=0 and s*a['w'][w]>0

def later_warning(a,ev):
    # Secondary analysis: H2 is initially not on side. Wait for alignment
    # at a future H4 close, only while the daily line has not returned yet.
    s=ev['side'];i=ev['bar']
    for j in range(i+1,min(i+LOOK+1,len(a['idx']))):
        if not preserved(a,ev,j):return
        d=a['dt'].searchsorted(a['idx'][j],side='right')-1
        if s*a['d'][d]>=0:return
        if h2state(a,j,s):return j

def entries(a,ev,i,ell,hk):
    """First occurrence per independent rule, strictly after warning except now."""
    out={'now':i}
    s=ev['side']; c=a['c']
    for j in range(i+1,min(i+LOOK+1,len(c))):
        if not preserved(a,ev,j):break
        three=c[j]>max(a['high'][j-3:j]) if s>0 else c[j]<min(a['low'][j-3:j])
        ordered=s*(c[j]-a['fast'][j])>0 and s*(a['fast'][j]-a['mid'][j])>0 and s*(a['mid'][j]-a['slow'][j])>0
        center=s*a['h'][j]>0 and s*(c[j]-ev['breakout'])>0
        scanner=ell[j]==s or hk[j]==s
        for arm,ok in [('price',three),('ema',three and ordered),('center',center),
                       ('elliott',ell[j]==s),('hook',hk[j]==s),('scanner',scanner),
                       ('joint',three and scanner)]:
            if ok:out.setdefault(arm,j)
    return out

def study(d,f,two,obj,sessions,refs):
    a=hd.prepare(d,f,two,sessions)
    candidates=[e for e in hd.detect(a) if e['daily_norm']<0 and e['h2_available']]
    if not candidates:return [],0,0
    ell,hk=scanner_signals(f,obj['ticker'],obj['market'],refs)
    arr=f[['Open','High','Low','Close']].to_numpy(float)
    rows=[]
    for ev in candidates:
        s=ev['side'];i=ev['bar']
        assert ev['h2_zero']==h2state(a,i,s)
        warnings=[('aligned' if ev['h2_zero'] else 'opposite',i)]
        if not ev['h2_zero']:
            nxt=later_warning(a,ev)
            if nxt is not None:warnings.append(('later',nxt))
        for group,k in warnings:
            tm=f.index[k];j=a['dt'].searchsorted(tm,side='right')-1
            assert s*a['d'][j]<0
            z=dict(**obj,hidden=ev['hidden'],side=s,origin=f.index[i],alert=tm,
                   group=group,alert_bar=k,daily_norm=s*a['d'][j]/a['da'][j],
                   prior=ev['p0'],pivot=ev['p1'],prev_macd=ev['m0'],new_macd=ev['m1'],
                   level=ev['breakout'],daily_close=a['dt'][j])
            if j+10<len(d) and a['dt'][j+10]<=END:
                order=np.flatnonzero(s*a['d'][j+1:j+11]>0)
                z['daily10']=int(len(order)>0)
                z['days_to_turn']=int(order[0]+1) if len(order) else 0
            for arm,at in entries(a,ev,k,ell,hk).items():
                result=hd.fill(arr,f.index,at,s,a['atr'][at])
                rows.append(dict(**z,arm=arm,decision=f.index[at],decision_bar=at,
                                 next_close=f.index[at+1] if at+1<len(f) else pd.NaT,
                                 h2_at_decision=h2state(a,at,s),**result))
    return rows,int(np.count_nonzero(ell)),int(np.count_nonzero(hk))

def scan(part):
    import official_h4 as h4
    import opportunity_test as data
    data.END=END
    end=END.tz_localize('UTC')
    pool=json.loads(POOL.read_text())[part::N]
    sessions={m:h4.schedule(m,end) for m in set(q['market'] for q in pool) if m in h4.EQUITY}
    refs={}
    if 'Greek Stocks' in sessions:
        for tick,m in [('^ATG','Greek Stocks'),('GREK','US ETFs')]:
            try:
                ref=h4.download(tick,m,end,sessions.get(m))
                if len(ref)>=250:
                    refs['greek']=ref.Close
                    print('GREEK_REF',tick,len(ref))
                    break
            except Exception:pass
    rows=[];cover=[]
    for i,obj in enumerate(pool,1):
        m,t=obj['market'],obj['ticker']
        try:
            d=data.daily(t)
            raw=h4.yf.download(t,start=hd.START.tz_localize('UTC').to_pydatetime(),end=end.to_pydatetime(),
               interval='1h',auto_adjust=True,progress=False,threads=False,timeout=25,prepost=False)
            f=h4.aggregate(raw.copy(),m,end,sessions.get(m))
            two=hd.aggregate_h2(raw.copy(),m,end,sessions.get(m))
            if min(len(f),len(two))<250 or len(d)<300:raise ValueError('short history')
            if END-min(f.index[-1],two.index[-1],d.index[-1])>pd.Timedelta(days=7):raise ValueError('stale')
            if m in h4.EQUITY:d=d[~((d.Volume==0)&(d.High==d.Low))]
            if m=='Greek Stocks' and 'greek' not in refs:raise ValueError('missing reference')
            res,el,h=study(d,f,two,obj,sessions.get(m),refs)
            rows.extend(res)
            cover.append(dict(**obj,status='ok',bars=len(f),rows=len(res),ell=el,hooks=h))
        except Exception as exc:
            if i<6 or type(exc)!=ValueError:print('SKIP',t,type(exc).__name__,str(exc)[:145],flush=True)
            cover.append(dict(**obj,status='error',reason=str(exc)[:120]))
        if i%30==0:print('PROGRESS',part,i,len(rows),flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(cover).to_csv(OUT/f'cov_{part}.csv.gz',index=False)
    assert rows
    pd.DataFrame(rows).to_csv(OUT/f'h2_{part}.csv.gz',index=False,float_format='%.13g')
    print('SHARD',part,len(rows),len(cover),sum(c['status']=='ok' for c in cover))
if __name__=='__main__':
    if sys.argv[1]=='pool':select()
    else:scan(int(sys.argv[1]))
