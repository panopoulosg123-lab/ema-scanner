"""Experimental non-Elliott FX control; fixed small menu of causal price-only hypotheses."""
import itertools,json
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_research as w
import wave3_market_research as m
OUT=Path("fx_alt_results")
COST=.001
FAMILIES=("pullback","breakout","range")
PARAMS=list(itertools.product(FAMILIES,(1.,1.5),(1.5,2.),(10,20),("both","LONG","SHORT")))
def indicators(f):
    a=w.averages(f);c=f.Close;h=f.High;l=f.Low
    up=h.diff();down=-l.diff()
    p=up.where((up>down)&(up>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    q=down.where((down>up)&(down>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    adx=(100*(p-q).abs()/(p+q).replace(0,np.nan)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    change=c.diff();gain=change.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean();loss=(-change.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100*gain/(gain+loss).replace(0,np.nan)
    wk=w.higher(f,"weekly")
    trendL=(a.e50>a.e200)&(c>a.e200)&wk.LONG.eq(True)
    trendS=(a.e50<a.e200)&(c<a.e200)&wk.SHORT.eq(True)
    hh=h.shift().rolling(20).max();ll=l.shift().rolling(20).min()
    return a.atr, {
      ("pullback","LONG"):trendL&(rsi.shift()<=40)&(rsi>40),
      ("pullback","SHORT"):trendS&(rsi.shift()>=60)&(rsi<60),
      ("breakout","LONG"):trendL&(adx>=20)&(c>hh)&(c.shift()<=hh.shift()),
      ("breakout","SHORT"):trendS&(adx>=20)&(c<ll)&(c.shift()>=ll.shift()),
      ("range","LONG"):(adx<20)&(rsi.shift()<=30)&(rsi>30),
      ("range","SHORT"):(adx<20)&(rsi.shift()>=70)&(rsi<70)}
def evaluate_trade(prices,i,sign,risk,r,hold):
    if i+1>=len(prices) or not np.isfinite(risk) or risk<=0:return None
    entry=prices[i+1,0];stop=entry-sign*risk;target=entry+sign*r*risk
    if min(entry,stop,target)<=0:return None
    for j in range(i+1,min(i+1+hold,len(prices))):
        op,hi,lo,cl=prices[j]
        adverse=lo if sign==1 else hi;fav=hi if sign==1 else lo
        if sign*(adverse-stop)<=0:
            px=op if sign*(op-stop)<0 else stop;return j,sign*(px/entry-1)
        if sign*(fav-target)>=0:return j,sign*(target/entry-1)
        if j==i+hold:return j,sign*(cl/entry-1)
    return -1,np.nan
def generate(f,t):
    if f.index.tz is not None:f=f.copy();f.index=f.index.tz_localize(None)
    a,signals=indicators(f);p=f[["Open","High","Low","Close"]].to_numpy(float)
    rows=[]
    for (family,side),s in signals.items():
        sign=1 if side=="LONG" else -1
        for i in np.flatnonzero(s.fillna(False).to_numpy()):
            if i<200 or f.index[i]<pd.Timestamp(w.EVAL_START):continue
            for atr,r,hold in itertools.product((1.,1.5),(1.5,2.),(10,20)):
                z=evaluate_trade(p,i,sign,atr*a.iloc[i],r,hold)
                if z is None:continue
                j,ret=z
                rows.append(dict(ticker=t,subgroup=m.group(t,"Forex"),date=f.index[i],direction=side,family=family,atr=atr,r=r,hold=hold,bar=i,endbar=j,exit_date=f.index[j] if j>=0 else pd.NaT,pnl=ret-w.COST))
    return rows
def subset(f,q,lo,hi):
    family,atr,r,hold,side=q
    g=f[(f.family==family)&(f.atr==atr)&(f.r==r)&(f.hold==hold)&(f.date>=lo)&(f.date<hi)]
    if side!="both":g=g[g.direction==side]
    g=g.sort_values(["ticker","bar"]);keep=[];last={}
    for i,t,b,e in zip(g.index,g.ticker,g.bar,g.endbar):
        if b<=last.get(t,-1):continue
        keep.append(i);last[t]=e if e>=0 else 10**12
    g=g.loc[keep]
    return g[g.pnl.notna()&(g.exit_date<hi)]
def main():
    universe=json.loads(Path("universe/wide_universe.json").read_text())
    rows=[];cover=[]
    for i in universe:
        if i["market"]!="Forex":continue
        t=i["ticker"]
        try:
            f=w.download(t)
            if len(f)<250:raise ValueError("insufficient data")
            r=generate(f,t);rows.extend(r);cover.append(dict(ticker=t,status="ok",events=len(r)))
        except Exception as e:cover.append(dict(ticker=t,status="error",error=str(e)))
        print("FX_ALT_SCAN",cover[-1],flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(cover).to_csv(OUT/"coverage.csv",index=False)
    if not rows:raise RuntimeError("no events")
    f=pd.DataFrame(rows);f.to_csv(OUT/"events.csv.gz",index=False,compression="gzip")
    results={}
    for cost in (.0005,.001,.003):
        candidates=[]
        for q in PARAMS:
            a,b=[m.stats(subset(f,q,*p),cost) for p in m.PERIODS[:2]]
            if a["n"]>=100 and b["n"]>=75 and m.qualifies(a,b):
                candidates.append((q,a,b))
        selected=None
        if candidates:
            q,a,b=max(candidates,key=lambda x:(min(x[1]["win_pct"],x[2]["win_pct"]),min(x[1]["n"],x[2]["n"])))
            g=subset(f,q,*m.PERIODS[2])
            selected=dict(rule=dict(zip(("family","atr_stop","target_r","hold","side"),q)),train=a,validation=b,test=m.stats(g,cost),stress={str(c):m.stats(g,c) for c in (.0005,.001,.003)},yearly={str(y):m.stats(z,cost) for y,z in g.groupby(g.date.dt.year)})
        results[str(cost)]={"qualified":len(candidates),"selected":selected}
    report={"configurations":len(PARAMS),"events":len(f),"requested":len(cover),"usable":sum(x["status"]=="ok" for x in cover),"scenarios":results}
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("FX_ALT_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
