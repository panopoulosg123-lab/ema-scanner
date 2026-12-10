"""Research only: MACD(12,26,9) phase swings and causal Elliott proxies.
No Telegram, broker, or production scanner imports. Existing research helpers read-only.
"""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_research as w

OUT=Path("macd_results")
START="2021-12-10"
END="2026-12-10"
SPLITS=[("2021-12-10","2024-01-01"),("2024-01-01",END)]
EXIT="r2_60"
COST=.003
SHARDS=16
# Frozen in advance; no parameter optimization.
VARIANTS=("pivot5_w1","macd_w1","macd_w1_atr","macd_w1_ema",
          "macd_w1_weekly","pivot5_w2","pivot5_w2_reversal",
          "macd_w2","macd_w2_reversal","macd_w2_reversal_ema",
          "macd_w2_reversal_weekly")

def macd_pivots(f):
    """Emit one extreme of completed phase on opposite crossover close.
    Half-open phase [first crossover, next crossover); cross candle belongs
    to new phase, preventing one bar being both swing high and low.
    Initial partial phase is ignored. Zero retains previous sign.
    Map confirmation index -> (kind, actual index, price).
    """
    hist=w.averages(f)["hist"].to_numpy()
    hi=f.High.to_numpy();lo=f.Low.to_numpy()
    direction=0;start=None;extreme=None;out={}
    for i,x in enumerate(hist):
        if not np.isfinite(x):continue
        side=1 if x>0 else -1 if x<0 else direction
        if not side:continue
        if side!=direction:
            if start is not None and extreme is not None:
                out[i]=(direction,extreme,float(hi[extreme] if direction==1 else lo[extreme]))
            start=i if direction else None
            direction=side;extreme=i
        elif extreme is None or (hi[i]>hi[extreme] if direction==1 else lo[i]<lo[extreme]):
            extreme=i
    return out

def reversal_setup(p,sign):
    # sign +1: preceding high/low/high/low must be falling, vice versa.
    if len(p)<4:return False
    a,b,c,d=p[-4:]
    return (a[0]==c[0]==sign and b[0]==d[0]==-sign and
            sign*(c[2]-a[2])<0 and sign*(d[2]-b[2])<0)

def snapshots(f,points,a):
    h=f.High.to_numpy();l=f.Low.to_numpy();c=f.Close.to_numpy()
    atr=a.atr.to_numpy();stack=[];active=None;wave2=None;seen1=set();seen2=set()
    # confirmed swings only. Update on confirmation, never on extreme date.
    for i in range(len(f)):
        q=points.get(i)
        if q:
            if stack and stack[-1][0]==q[0]:
                if q[0]*(q[2]-stack[-1][2])>0:stack[-1]=q
                else:q=None
            else:stack.append(q)
        if q:
            active=None;wave2=None
            sign=-q[0]
            if reversal_setup(stack,sign):
                z=stack[-1];level=stack[-2]
                active=(sign,z,level,i)
            if len(stack)>=3:
                z,p,b=stack[-3:];sign=p[0]
                imp=sign*(p[2]-z[2]);depth=sign*(p[2]-b[2])
                if imp>0 and np.isfinite(atr[p[1]]) and atr[p[1]]>0 and imp>=2*atr[p[1]] and .236<=depth/imp<=.95 and b[1]-z[1]<=150:
                    # Reversal known before wave2 confirmation: prior
                    # down/up structure followed by wave1 closing beyond last LH/HL.
                    rev=False
                    if len(stack)>=6 and reversal_setup(stack[:-2],sign):
                        level=stack[-4][2]
                        rev=bool(np.any(sign*(c[z[1]+1:p[1]+1]-level)>0))
                    wave2=(sign,z,p,b,i,rev)
        if active:
            sign,z,level,known=active
            key=(sign,z[1],level[1])
            extreme=np.min(l[z[1]:i+1]) if sign==1 else np.max(h[z[1]:i+1])
            if i-known>40 or sign*(extreme-z[2])<0:active=None
            elif key not in seen1 and sign*(c[i]-level[2])>0:
                seen1.add(key)
                leg=sign*(level[2]-z[2])/atr[z[1]] if atr[z[1]]>0 else 0
                yield dict(bar=i,sign=sign,stage="w1",stop=z[2],origin=z[1],
                           extreme=z[1],delay=i-z[1],reversal=True,atr_gate=leg>=2,
                           level=level[2])
        if wave2:
            sign,z,p,b,known,rev=wave2
            key=(sign,z[1],p[1],b[1])
            extreme=np.min(l[b[1]:i+1]) if sign==1 else np.max(h[b[1]:i+1])
            if i-known>15 or sign*(extreme-b[2])<0:wave2=None
            elif i==known and key not in seen2 and sign*(c[i]-b[2])>0:
                seen2.add(key)
                yield dict(bar=i,sign=sign,stage="w2",stop=b[2],origin=z[1],
                           extreme=b[1],delay=i-b[1],reversal=rev,atr_gate=True,
                           level=p[2])

def weekly_sign(f):
    # Calendar weeks incl weekends; only available next Monday.
    weekly=f.resample("W-SUN").agg({"Open":"first","High":"max","Low":"min","Close":"last"}).dropna()
    weekly.index=weekly.index+pd.Timedelta(days=1)
    hist=w.averages(weekly)["hist"]
    return np.sign(hist).reindex(f.index,method="ffill").to_numpy()

def events(f,ticker,market):
    f=f.copy()
    if f.index.tz is not None:f.index=f.index.tz_localize(None)
    a=w.averages(f);ws=weekly_sign(f);arr=f[["Open","High","Low","Close"]].to_numpy(float)
    hist=a["hist"].to_numpy();e8=a.e8.to_numpy();e21=a.e21.to_numpy();e50=a.e50.to_numpy();atr=a.atr.to_numpy()
    rows=[]
    for method,points in (("pivot5",w.pivots(f,5)),("macd",macd_pivots(f))):
        for ev in snapshots(f,points,a):
            i=ev["bar"];sign=ev["sign"]
            if i<200 or f.index[i]<pd.Timestamp(START) or not np.isfinite(atr[i]) or atr[i]<=0:continue
            stop=ev["stop"]-sign*.15*atr[i]
            risk,res=w.outcomes(arr,i,sign,stop)
            if not np.isfinite(risk) or not np.isfinite(res[EXIT]):continue
            end=res[EXIT+"_end"]
            ema=sign*(e8[i]-e21[i])>0 and sign*(arr[i,3]-e50[i])>0 and sign*hist[i]>0
            rows.append(dict(ticker=ticker,market=market,method=method,stage=ev["stage"],
                side="LONG" if sign==1 else "SHORT",date=str(f.index[i].date()),entry=str(f.index[i+1].date()),
                end=str(f.index[end].date()),bar=i,endbar=end,risk=risk,ret=res[EXIT]-(COST-w.COST),
                reversal=ev["reversal"],atr_gate=ev["atr_gate"],ema=ema,weekly=sign*ws[i]>0,
                delay=ev["delay"],origin=str(f.index[ev["origin"]].date()),extreme=str(f.index[ev["extreme"]].date())))
    return rows

def select(df,v):
    method,stage,*flags=v.split("_")
    f=df[(df.method==method)&(df.stage==stage)]
    for k in flags:
        f=f[f["atr_gate" if k=="atr" else k]]
    return f

def nonoverlap(f):
    keep=[];until={}
    for row in f.sort_values(["ticker","bar","side"]).itertuples():
        if row.bar<=until.get(row.ticker,-1):continue
        until[row.ticker]=row.endbar;keep.append(row.Index)
    return f.loc[keep]

def stat(f):
    s=w.stat(f.ret,f.risk)
    s["tickers"]=int(f.ticker.nunique())
    s["delay"]=round(float(f.delay.median()),1) if len(f) else None
    s["payoff"]=round(float(f.loc[f.ret>0,"ret"].mean()/-f.loc[f.ret<0,"ret"].mean()),3) if (f.ret>0).any() and (f.ret<0).any() else None
    # Mean and PF after higher roundtrip cost, same signal set.
    s["stress_mean_pct"]=round(float((f.ret-.003).mean()*100),5) if len(f) else None
    return s

def scan(shard,shards):
    u=json.loads(Path("universe/wide_universe.json").read_text())
    rows=[];cov=[];items=u[shard::shards]
    for j,item in enumerate(items,1):
        t=item["ticker"];m=item["market"]
        try:
            f=w.download(t)
            if len(f)<250:raise ValueError("insufficient daily data")
            es=events(f,t,m);rows.extend(es)
            cov.append(dict(ticker=t,market=m,status="ok",bars=len(f),events=len(es)))
        except Exception as e:cov.append(dict(ticker=t,market=m,status="error",error=str(e),events=0))
        if j%10==0 or j==len(items):print("MACD_PROGRESS",shard,j,len(items),len(rows),flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(OUT/"events.csv.gz",index=False,compression="gzip")
    pd.DataFrame(cov).to_csv(OUT/"coverage.csv",index=False)

def aggregate(shards):
    parts=sorted(Path("macd_parts").glob("macd-shard-*"))
    assert len(parts)==shards
    cov=pd.concat([pd.read_csv(x/"coverage.csv") for x in parts],ignore_index=True)
    assert len(cov)==len(json.loads(Path("universe/wide_universe.json").read_text()))==cov.ticker.nunique()
    df=pd.concat([pd.read_csv(x/"events.csv.gz") for x in parts],ignore_index=True)
    if df.empty:raise ValueError("no events")
    markets=sorted(cov.market.unique())
    report=dict(requested=len(cov),usable=int((cov.status=="ok").sum()),events=len(df),
                coverage=cov.groupby(["market","status"]).size().unstack(fill_value=0).to_dict("index"),
                splits=SPLITS,cost=COST,exit=EXIT,results={})
    records=[]
    for v in VARIANTS:
        f=select(df,v)
        results={}
        for lo,hi in [(START,END),*SPLITS]:
            g=nonoverlap(f[(f.date>=lo)&(f.end<hi)])
            period="all" if lo==START and hi==END else "early" if lo==START else "late"
            res={}
            for market in ["ALL",*markets]:
                z=g if market=="ALL" else g[g.market==market]
                res[market]=stat(z)
                for side in ["LONG","SHORT"]:
                    records.append(dict(variant=v,period=period,market=market,side=side,**stat(z[z.side==side])))
                records.append(dict(variant=v,period=period,market=market,side="ALL",**res[market]))
            results[period]=res
        report["results"][v]=results
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT/"events.csv.gz",index=False,compression="gzip");cov.to_csv(OUT/"coverage.csv",index=False)
    pd.DataFrame(records).to_csv(OUT/"metrics.csv",index=False)
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    # Compact output for remote review; detailed files remain artifacts.
    compact={k:{p:{m:[s["n"],s["wins"],s["win_pct"],s["mean_pct"],s["pf"],s["payoff"],s["delay"]] for m,s in q.items()} for p,q in a.items()} for k,a in report["results"].items()}
    print("MACD_REPORT="+json.dumps({**{k:v for k,v in report.items() if k!="results"},"results":compact},separators=(",",":"),allow_nan=False),flush=True)

def selftest():
    rng=np.random.default_rng(42)
    n=1600;x=np.arange(n);c=100+8*np.sin(x/17)+3*np.sin(x/4)+np.cumsum(rng.normal(0,.35,n))
    f=pd.DataFrame({"Open":c,"High":c+1,"Low":c-1,"Close":c},index=pd.date_range("2020-01-01",periods=n))
    a=w.averages(f);p=macd_pivots(f);ev=list(snapshots(f,p,a))
    assert len(p)>10 and len(ev)>0
    assert all(k>v[1] for k,v in p.items())
    for cut in (300,600,900,1200,1500):
        ff=f.iloc[:cut];pp=macd_pivots(ff)
        assert pp=={k:v for k,v in p.items() if k<cut}
        assert list(snapshots(ff,pp,w.averages(ff)))==[v for v in ev if v["bar"]<cut]
    assert all(p[k][0]!=p[j][0] for k,j in zip(list(p),list(p)[1:]))
    print("MACD_CAUSAL_TEST_OK",len(p),len(ev))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["scan","aggregate","selftest"]);p.add_argument("--shard",type=int,default=0);p.add_argument("--shards",type=int,default=SHARDS);a=p.parse_args()
    if a.mode=="selftest":selftest()
    elif a.mode=="scan":scan(a.shard,a.shards)
    else:aggregate(a.shards)
