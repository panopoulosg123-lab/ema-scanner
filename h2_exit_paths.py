"""One-off exit comparison for frozen H2/H4 decisions from run 49183946029.
No production writes. Each trajectory is in percent of the entry, not prices.
Legacy entry times and the ATR/entry ratio are kept fixed. New tickers are
selected deterministically from the US listings excluding all previous IDs.
"""
import hashlib,io,json,re,sys,time
from pathlib import Path
import numpy as np
import pandas as pd
import h2_warning_study as w
import hidden_divergence_research as hd
BASE=Path('h2_data')
OUT=Path('exit_parts')
N=12
def read(part):
    return pd.concat([pd.read_csv(BASE/f'{part}_{i}.csv.gz',na_values=[''],keep_default_na=False) for i in range(18)],ignore_index=True)
def previous():
    assert hashlib.sha256(b''.join(p.read_bytes() for p in sorted(BASE.glob('*.gz')))).hexdigest()=='73dc3058c98573b9a0ed5a4f2b038db94c17ec579474d8bea3a3650fe8130641'
    c=read('cov');v=read('h2')
    g=v[(v.arm=='ema')&(v.group=='aligned')&v.hidden&(v.status=='closed')].sort_values(['ticker','decision'])
    assert len(c)==3269 and c.ticker.is_unique
    assert len(g)==135 and (g.net>0).sum()==61 and g.ticker.nunique()==130
    assert np.isclose(g.net.mean(),1.16917799797)
    assert (g.groupby('ticker').decision_bar.diff().dropna()>20).all()
    return c,g
def new_universe(known):
    import requests
    from scanner import NASDAQ_URLS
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
        except Exception as exc:print('DIRECTORY_UNAVAILABLE',symbol,str(exc)[:100])
    out=[]
    for m,lim in [('US Stocks',1200),('US ETFs',400)]:
        names=sorted((t for t in other if other[t]==m),key=lambda t:hashlib.sha256(('EXIT-1214:'+t).encode()).hexdigest())[:lim]
        out.extend(dict(ticker=t,market=m,sample='fresh') for t in names)
        print('FRESH',m,len(names))
    return out
def prepare():
    c,g=previous()
    old=[]
    for t,q in g.groupby('ticker'):
        events=q[['decision','next_close','side','risk_pct','entry','net','fixed20','reason','exit_close']].to_dict('records')
        old.append(dict(ticker=t,market=q.market.iloc[0],sample=q['sample'].iloc[0],events=events))
    pool=old+new_universe(set(c.ticker))
    assert len(pool)==len(set(x['ticker'] for x in pool))
    Path('exit_pool.json').write_text(json.dumps(pool,sort_keys=True))
    print('FROZEN',len(old),len(g),int((g.net>0).sum()),g.net.mean())
def fresh_events(f,raw,m,t,sessions,end):
    import opportunity_test as data
    data.END=hd.END
    d=data.daily(t);two=hd.aggregate_h2(raw.copy(),m,end,sessions)
    if min(len(f),len(two))<250 or len(d)<300:raise ValueError('short history')
    if hd.END-min(f.index[-1],two.index[-1],d.index[-1])>pd.Timedelta(days=7):raise ValueError('stale')
    d=d[~((d.Volume==0)&(d.High==d.Low))]
    a=hd.prepare(d,f,two,sessions)
    blank=np.zeros(len(f),dtype=np.int8);dates=[]
    arr=f[['Open','High','Low','Close']].to_numpy(float)
    for e in hd.detect(a):
        if not (e['hidden'] and e['daily_norm']<0 and e['h2_zero']):continue
        j=w.entries(a,e,e['bar'],blank,blank).get('ema')
        if j is not None:dates.append((j,e['bar'],e['side']))
    out=[];last=-1
    for j,k,s in sorted(dates):
        # Reserve full 20 bars for all arms, independent of exit selection.
        if j<=last:continue
        q=hd.fill(arr,f.index,j,s,a['atr'][j])
        if q['status']!='closed':continue
        last=j+20
        out.append(dict(decision=str(f.index[j]),next_close=str(f.index[j+1]),side=int(s),
            risk_pct=q['risk_pct'],entry=q['entry'],net=q['net'],fixed20=q['fixed20'],
            reason=q['reason'],exit_close=str(q['exit_close'])))
    return out
def windows(obj,f,events):
    if not events:return []
    g=hd.averages(f)
    arr=f[['Open','High','Low','Close']].to_numpy(float)
    idx=f.index;rows=[]
    for e in events:
        k=idx.get_loc(pd.Timestamp(e['decision']))
        assert k+20<len(f) and idx[k+1]==pd.Timestamp(e['next_close']), 'next timestamp mismatch'
        o=arr[k+1,0];ratio=e['risk_pct']/1.5
        row=dict(sample=obj['sample'],ticker=obj['ticker'],market=obj['market'],decision=idx[k],
              side=e['side'],ref_entry=e['entry'],ref_net=e['net'],ref_hold=e['fixed20'],
              ref_reason=e['reason'],ref_exit=e['exit_close'],atr_pct=ratio,
              entry_delta_pct=100*(o/e['entry']-1),fresh_atr_pct=100*g.atr.iat[k]/o)
        for j in range(k,k+21):
            op,hi,lo,cl=100*(arr[j]/o-1)
            rows.append(dict(**row,bar=j-k,stamp=idx[j],op=op,hi=hi,lo=lo,cl=cl,
                hist=100*g['hist'].iat[j]/o,ema21=100*(g.e21.iat[j]/o-1)))
    return rows
def shard(part):
    import official_h4 as h4
    pool=json.loads(Path('exit_pool.json').read_text())[part::N]
    end=hd.END.tz_localize('UTC')
    sess={m:h4.schedule(m,end) for m in set(q['market'] for q in pool)}
    rows=[];cov=[]
    for ix,obj in enumerate(pool):
        t=obj['ticker'];m=obj['market'];s=sess[m];sample=obj['sample']
        for attempt in range(3 if sample!='fresh' else 1):
            try:
                raw=h4.yf.download(t,start=hd.START.tz_localize('UTC').to_pydatetime(),end=end.to_pydatetime(),
                   interval='1h',auto_adjust=True,progress=False,threads=False,timeout=25,prepost=False)
                f=h4.aggregate(raw.copy(),m,end,s)
                events=obj['events'] if sample!='fresh' else fresh_events(f,raw,m,t,s,end)
                rr=windows(obj,f,events)
                rows.extend(rr)
                cov.append(dict(ticker=t,market=m,sample=sample,status='ok',trades=len(events)))
                break
            except Exception as exc:
                why=type(exc).__name__+' '+str(exc)[:130]
                if sample!='fresh':print('CHECK',t,why,flush=True);time.sleep(1)
        else:cov.append(dict(ticker=t,market=m,sample=sample,status='error',reason=why))
        if (ix+1)%40==0:print('PROGRESS',ix+1,len(rows)//21,flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(cov).to_csv(OUT/f'cov_{part}.csv.gz',index=False)
    assert rows
    pd.DataFrame(rows).to_csv(OUT/f'paths_{part}.csv.gz',index=False,float_format='%.15g')
    print('PART',part,len(cov),len(rows)//21,sum(x['status']=='ok' for x in cov))
if __name__=='__main__':
    if sys.argv[1]=='prepare':prepare()
    else:shard(int(sys.argv[1]))
