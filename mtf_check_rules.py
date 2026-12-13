"""Reconstruct the production rule components only on the study's 517 historical bars."""
import json,sys
from pathlib import Path
import numpy as np
import pandas as pd
import official_h4 as h4
from mtf_zero_events import END,align,phase_peaks,averages
from opportunity_hook import detect

def info(f,t,m,refs):
    policy=h4.CONFIG['markets'][m]
    rule=policy['rule']
    g=h4.base.candidate_signals(f,t,m,rule,refs).reset_index(drop=True)
    records=[]
    if not g.empty:
        feat=pd.DataFrame(h4.addon.indicators(f,g))
        g=g.join(feat.set_index('idx'))
        records=h4.paper.simulate(f,g[g[policy['gate']]],rule)
    out=pd.DataFrame(index=f.index)
    v=averages(f)
    out['ema']=((v.e8>v.e21)&(v.e21>v.e50))
    out['ema200']=out.ema & (v.e50>v.e200)
    out['e8e21']=v.e8>v.e21
    out['pos_hist']=v['hist']>0
    out['hook']=detect(v)==1
    out['elliott']=out.index.isin([pd.Timestamp(e['signal_date']) for e in records if e['direction']=='LONG' and e['status']!='skipped_overlap'])
    out['shape']=[bool(q and q[3]==1) for q in h4.w.structure(f,rule['span'])]
    out['wave1']=[bool(q and q[3]==1 and f.Close.iat[i]>q[1][2]) for i,q in enumerate(h4.w.structure(f,rule['span']))]
    return out

def refs(m,ts,dr,hr):
    if m!='Greek Stocks':return
    for target,tf in [(dr,'D'),(hr,'H')]:
        if target:continue
        for sym,market in [('^ATG','Greek Stocks'),('GREK','US ETFs')]:
            try:
                f=h4.base.legacy.download(sym,str(END.date())) if tf=='D' else h4.download(sym,market,ts)
                if len(f)>=250:target['greek']=f.Close;break
            except Exception:pass
        assert target

def run(part):
    raw=pd.concat([pd.read_csv(x,keep_default_na=False,parse_dates=['time']) for x in Path('event_study').glob('events_*.csv.gz')])
    cases=raw[raw.start&raw.live&raw.rise&raw.dp]
    assert len(cases)==517
    markets={i['ticker']:i['market'] for i in json.loads(Path('official_universe.json').read_text())}
    ts=END.tz_localize('UTC')
    sessions={m:h4.schedule(m,ts) for m in h4.EQUITY}
    hr={};dr={};out=[]
    for t in sorted(cases.ticker.unique())[part::12]:
        m=markets[t]
        try:
            refs(m,ts,dr,hr)
            f=h4.download(t,m,ts,sessions.get(m))
            d=h4.base.legacy.download(t,str(END.date()))
            hi=info(f,t,m,hr)
            di=info(d,t,m,dr)
            weekly=d.resample('W-SUN').agg(dict(Open='first',High='max',Low='min',Close='last')).dropna()
            wh=pd.Series(detect(averages(weekly))==1,index=weekly.index+pd.Timedelta(days=1))
            a=align(f,d,m,sessions.get(m))
            g=averages(f)
            peak=phase_peaks(f,g.macd,g['hist'])
            for st in cases.loc[cases.ticker==t,'time']:
                if st not in f.index:continue
                i=f.index.get_loc(st);j=int(a.dcount.iat[i])
                rec=dict(ticker=t,time=st,close=f.Close.iat[i],hmac=g.macd.iat[i],p=peak.price.iat[i],
                         dmac=a.d.iat[i],signalup=a.signalup.iat[i],wmac=a.w.iat[i],whook=bool(wh.get(a.wtime.iat[i],False)))
                for pref,fr,k in [('D',di,j),('H',hi,i)]:
                    rec.update({pref+field:bool(val) for field,val in fr.iloc[k].items()})
                out.append(rec)
        except Exception as e:print('SKIP',t,type(e).__name__,str(e)[:120],flush=True)
    Path('events').mkdir(exist_ok=True)
    pd.DataFrame(out).to_csv('events/rules_'+str(part)+'.csv.gz',index=False)
    print('MATCHES',len(out),flush=True)
if __name__=='__main__':run(int(sys.argv[1]))
