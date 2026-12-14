"""One-off historical replay of both directions, no notifications or live writes."""
import json,sys
from pathlib import Path
from collections import Counter,defaultdict
import numpy as np
import pandas as pd
import official_h4 as h
import official_scanner as d
N=18
end=pd.Timestamp('2026-12-13',tz='UTC')
root=Path('directions')
def audit(index):
    import v2_reference as old
    items=json.loads(h.UNIVERSE.read_text())[index::N]
    sessions={q:h.schedule(q,end) for q in set(v['market'] for v in items) if q in h.EQUITY}
    refs={'1D':{},'H4':{}}
    def fetch(t,m,tf):
        if tf=='1D':return h.base.legacy.download(t,str(end.date()))
        return h.download(t,m,end,sessions.get(m))
    if 'Greek Stocks' in sessions:
        for tf in refs:
            for t,m in [('^ATG','Greek Stocks'),('GREK','US ETFs')]:
                try:
                    x=fetch(t,m,tf)
                    if len(x)>=250:refs[tf]['greek']=x.Close;break
                except Exception:pass
    results=[];cov=[]
    for j,obj in enumerate(items):
        t=obj['ticker'];m=obj['market']
        for tf in ('1D','H4'):
            try:
                f=fetch(t,m,tf)
                if len(f)<250 or end.tz_localize(None)-f.index[-1]>pd.Timedelta(days=7):raise ValueError('history')
                if m=='Greek Stocks' and not refs[tf]:raise ValueError('no reference')
            except Exception:
                cov.append([tf,m,t,0]);continue
            base,second=d.policies(m)
            records,sig=h.compute(f,t,m,refs[tf])
            original,old_signal=old.compute(f,t,m,refs[tf])
            assert [r for r in records if r['direction']==base['rule']['side']]==original
            if old_signal:assert sig==old_signal
            if tf=='1D':
                new=d.latest_signal(f,t,m,refs[tf])
                assert (new or {}).get('direction')==(sig or {}).get('direction')
            cov.append([tf,m,t,1])
            for q in records:
                dt=pd.Timestamp(q['signal_date'])
                if tf=='1D' and dt<pd.Timestamp('2021-12-13'):continue
                if f.index.get_loc(dt)<249:continue
                results.append([tf,m,t,q['direction'],q['direction']==second['rule']['side'],str(dt),q['status'],q.get('net_pct')])
        if j%20==0:print('Progress',index,j)
    root.mkdir(exist_ok=True)
    (root/f'part-{index}.json').write_text(json.dumps([cov,results],allow_nan=False))
    print('V2_PARITY_OK',index,len(cov),len(results))
def collect():
    c=[];r=[]
    for k in range(N):
        a,b=json.loads((root/f'part-{k}.json').read_text());c+=a;r+=b
    assert len(c)==3338==len(set((v[0],v[2]) for v in c))
    cv=pd.DataFrame(c,columns=['tf','market','ticker','ok'])
    m=pd.DataFrame(r,columns=['tf','market','ticker','side','new','decision','status','net'])
    m.to_csv(root/'signals.csv',index=False)
    cv.to_csv(root/'coverage.csv',index=False)
    print(cv.groupby(['tf','market']).ok.agg(['count','sum']))
    assert cv.groupby('tf').ok.sum().min()>1000
    z=m[m.status=='closed']
    for new in (False,True):
        v=z[z.new==new]
        for (tf,mk,side),g in v.groupby(['tf','market','side']):
            print('SIDE',int(new),tf,mk,side,len(g),int((g.net>0).sum()),round(g.net.mean(),5))
        for tf,g in v.groupby('tf'):
            print('SUMMARY',int(new),tf,len(g),int((g.net>0).sum()),round(g.net.mean(),5))
if __name__=='__main__':
    if sys.argv[1]=='collect':collect()
    else:audit(int(sys.argv[1]))
