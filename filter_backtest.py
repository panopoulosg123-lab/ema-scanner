"""Causal filter study on frozen broad backtest signals, without changing production."""
import argparse, json, math, time
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf

START="2018-12-01"
END="2026-12-07"
H4_START="2024-12-20"
H4_EVAL="2025-04-01"
N=16
FEATURES=["weekly","ma","ema200","elliott","fib","breakout","macd_rsi","adx","volume","atr","relative"]
ALL=FEATURES+["h4"]
WEIGHTS={"weekly":20,"ma":10,"ema200":10,"elliott":15,"fib":10,"breakout":5,"macd_rsi":10,"adx":5,"volume":5,"atr":5,"relative":5,"h4":15}
BENCH={"US Stocks":"SPY","US ETFs":"SPY","Greek Stocks":"GREK","Crypto":"BTC-USD","Commodities":"DBC"}
OUT=Path("filter_results")

def download(ticker, interval="1d"):
    start=START if interval=="1d" else H4_START
    f=yf.download(ticker,start=start,end=END,interval=interval,auto_adjust=True,progress=False,threads=False,timeout=25)
    if isinstance(f.columns,pd.MultiIndex): f.columns=f.columns.get_level_values(0)
    f=f.dropna(subset=["Open","High","Low","Close"]).sort_index()
    return f.loc[~f.index.duplicated(keep="last")]

def daily_features(f,bench):
    if f.index.tz is not None: f=f.copy(); f.index=f.index.tz_localize(None)
    c,h,l=f.Close,f.High,f.Low
    d=pd.DataFrame(index=f.index)
    a,b=c.ewm(span=8,adjust=False).mean(),c.ewm(span=21,adjust=False).mean()
    s=c.rolling(50).mean()
    e=c.ewm(span=200,adjust=False,min_periods=200).mean()
    d["ma_long"]=(a>b)&(b>s)&(a.diff()>0)&(b.diff()>0)&(s.diff()>=0)
    d["ma_short"]=(a<b)&(b<s)&(a.diff()<0)&(b.diff()<0)&(s.diff()<=0)
    d["ema200_long"]=(c>e)&(s>e)&(e.diff(5)>0)
    d["ema200_short"]=(c<e)&(s<e)&(e.diff(5)<0)
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    d["atr"]=(atr>0)&((c-b).abs()<=2*atr)
    up=h.diff(); down=-l.diff()
    plus=up.where((up>down)&(up>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    minus=down.where((down>up)&(down>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    dx=(100*(plus-minus).abs()/(plus+minus).replace(0,np.nan))
    adx=dx.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    d["adx"]=adx>=20
    delta=c.diff()
    gain=delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100-100/(1+gain/loss.replace(0,np.nan))
    macd=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    hist=macd-macd.ewm(span=9,adjust=False).mean()
    d["macd_rsi_long"]=(hist.diff()>0)&(rsi>=50)&(rsi<=75)
    d["macd_rsi_short"]=(hist.diff()<0)&(rsi<=50)&(rsi>=25)
    if "Volume" in f:
        v=f.Volume
        avg=v.shift().rolling(20,min_periods=15).mean()
        d["volume"]=((v>=1.2*avg)&(v>0)).where((v>0)&(avg>0),np.nan)
    else: d["volume"]=np.nan
    if bench is not None:
        br=bench.reindex(f.index,method="ffill").pct_change(20,fill_method=None)
        rel=c.pct_change(20,fill_method=None)-br
        d["relative_long"]=(rel>0).where(rel.notna(),np.nan)
        d["relative_short"]=(rel<0).where(rel.notna(),np.nan)
    else: d["relative_long"]=d["relative_short"]=np.nan
    d["breakout_long"]=c>h.shift().rolling(5).max()
    d["breakout_short"]=c<l.shift().rolling(5).min()
    # Pivot becomes known only 3 bars AFTER its date. Never revise already emitted rows.
    piv=[]
    hh,ll,cc,aa=h.to_numpy(),l.to_numpy(),c.to_numpy(),atr.to_numpy()
    el=np.zeros(len(f),bool); es=el.copy(); fl=el.copy(); fs=el.copy()
    for i in range(6,len(f)):
        j=i-3
        high=hh[j]>=np.max(hh[j-3:j+4]) and hh[j]>np.max(np.r_[hh[j-3:j],hh[j+1:j+4]])
        low=ll[j]<=np.min(ll[j-3:j+4]) and ll[j]<np.min(np.r_[ll[j-3:j],ll[j+1:j+4]])
        if high != low:
            kind=1 if high else -1; price=hh[j] if high else ll[j]
            if piv and piv[-1][0]==kind:
                if kind*(price-piv[-1][2])>0: piv[-1]=(kind,j,price)
            else: piv.append((kind,j,price))
        if len(piv)<3: continue
        p0,p1,p2=piv[-3:]
        if i-p2[1]>40 or p2[1]-p0[1]>100 or not np.isfinite(aa[p1[1]]): continue
        sign=p1[0]; impulse=sign*(p1[2]-p0[2]); correction=sign*(p1[2]-p2[2])
        if impulse<=0: continue
        ratio=correction/impulse
        current_extreme= min(ll[p2[1]:i+1]) if sign==1 else max(hh[p2[1]:i+1])
        valid=impulse>=2*aa[p1[1]] and 0<ratio<1 and sign*(current_extreme-p0[2])>0 and sign*(cc[i]-p2[2])>0
        if sign==1: el[i]=valid; fl[i]=valid and .45<=ratio<=.82
        else: es[i]=valid; fs[i]=valid and .45<=ratio<=.82
    d["elliott_long"]=el; d["elliott_short"]=es
    d["fib_long"]=fl; d["fib_short"]=fs
    return d

def h4_series(f):
    if f.empty or f.index.tz is None: return None
    c=f.Close.copy(); c.index=c.index.tz_convert("UTC")
    g=c.resample("4h",label="right",closed="left")
    c=g.last().loc[g.count()==4].dropna()
    a=c.ewm(span=8,adjust=False,min_periods=8).mean()
    b=c.ewm(span=21,adjust=False,min_periods=21).mean()
    s=c.rolling(50).mean()
    return pd.DataFrame({"long":((a>b)&(b>s)&(a.diff()>0)&(b.diff()>0)).where(s.notna()),"short":((a<b)&(b<s)&(a.diff()<0)&(b.diff()<0)).where(s.notna())})

def cutoff(date,market):
    d=pd.Timestamp(date).normalize()
    if market.startswith("US "): return (d+pd.Timedelta(hours=16)).tz_localize("America/New_York").tz_convert("UTC")
    if market=="Greek Stocks": return (d+pd.Timedelta(hours=17,minutes=20)).tz_localize("Europe/Athens").tz_convert("UTC")
    if market=="Crypto": return (d+pd.Timedelta(days=1)).tz_localize("UTC")
    return d.tz_localize("UTC") # conservative for variable settlement/FX hours

def scan(shard):
    ev=pd.read_csv("frozen/events.csv",parse_dates=["date","entry_date","exit_date"])
    ev=ev[(ev.timeframe=="1D")&(ev.horizon==20)].copy()
    tickers=sorted(ev.ticker.unique())[shard::N]
    benches={}
    for market,t in BENCH.items():
        try:
            f=download(t); c=f.Close
            if c.index.tz is not None: c=c.copy(); c.index=c.index.tz_localize(None)
            benches[market]=c
        except Exception as exc: print("Benchmark unavailable",market,exc,flush=True)
    records=[]; failures=[]
    OUT.mkdir(exist_ok=True)
    for i,t in enumerate(tickers,1):
        sub=ev[ev.ticker==t]
        market=sub.market.iloc[0]
        try:
            f=download(t); feat=daily_features(f,benches.get(market))
            intraday=None
            if (sub.date>=H4_EVAL).any():
                try: intraday=h4_series(download(t,"1h"))
                except Exception as exc: print("H4 unavailable",t,exc,flush=True)
            for _,r in sub.iterrows():
                row=r.to_dict()
                day=r.date.normalize()
                side="long" if r.alert.startswith("LONG") else "short"
                row["weekly"]=r.weekly_aligned if pd.notna(r.weekly_aligned) else np.nan
                if day in feat.index:
                    a=feat.loc[day]
                    for name in FEATURES[1:]:
                        key=name+"_"+side if name+"_"+side in a.index else name
                        row[name]=a[key]
                else:
                    for name in FEATURES[1:]: row[name]=np.nan
                row["h4"]=np.nan
                if day>=pd.Timestamp(H4_EVAL) and intraday is not None:
                    at=cutoff(day,market)
                    v=intraday.loc[intraday.index<=at,side]
                    if len(v) and at-v.index[-1]<=pd.Timedelta(days=5): row["h4"]=v.iloc[-1]
                records.append(row)
        except Exception as exc:
            failures.append({"ticker":t,"error":str(exc)})
            for _,r in sub.iterrows(): records.append({**r.to_dict(),**{k:np.nan for k in ALL}})
        if i%10==0 or i==len(tickers):
            print(f"FILTER_PROGRESS {shard} {i}/{len(tickers)} rows={len(records)}",flush=True)
            pd.DataFrame(records).to_csv(OUT/"features.csv",index=False)
            pd.DataFrame(failures,columns=["ticker","error"]).to_csv(OUT/"errors.csv",index=False)

def aggregate():
    parts=sorted(Path("filter_parts").glob("filter-shard-*"))
    if len(parts)!=N: raise RuntimeError(f"Missing shards {len(parts)}/{N}")
    df=pd.concat([pd.read_csv(x/"features.csv",parse_dates=["date","exit_date"]) for x in parts],ignore_index=True)
    base=pd.read_csv("frozen/events.csv")
    expected=base[(base.timeframe=="1D")&(base.horizon==20)]
    if len(df)!=len(expected) or df.duplicated(["ticker","date","alert"]).any(): raise RuntimeError("Frozen signal mismatch")
    for k in ALL:
        df[k]=df[k].map(lambda v: (1.0 if str(v).lower() in ("true","1","1.0") else 0.0 if str(v).lower() in ("false","0","0.0") else np.nan))
    df["win"]=df.net_return>0
    df["gross_win"]=df.gross_return>0
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT/"features.csv",index=False)
    def metric(x):
        n=len(x)
        if not n: return {"n":0,"wins":0,"win_pct":None,"gross_pct":None,"mean_pct":None}
        return {"n":n,"wins":int(x.win.sum()),"win_pct":round(100*x.win.mean(),3),"gross_pct":round(100*x.gross_win.mean(),3),"mean_pct":round(100*x.net_return.mean(),4)}
    def select(x,keys,score=None):
        if not keys: return x
        if score is None: return x[x[keys].eq(1).all(axis=1)]
        weights=pd.Series({k:WEIGHTS[k] for k in keys})
        points=x[keys].mul(weights).sum(axis=1)/weights.sum()*100
        return x[points>=score]
    def study(keys,eligible,start,label):
        x=df[df[keys].notna().all(axis=1)&eligible].copy()
        # Purge the 20-bar outcome across split boundaries.
        development=x[(x.date>=pd.Timestamp(start))&(x.date<pd.Timestamp("2026-01-01"))&(x.exit_date<pd.Timestamp("2026-01-01"))]
        test=x[x.date>=pd.Timestamp("2026-01-01")]
        # Predeclared score and greedy backward ablation. Optimize only development.
        # Minimum sample prevents choosing 100% on a few observations.
        min_n=100
        path=[]; active=keys[:]
        def row(ks): return {"filters":ks[:],"development":metric(select(development,ks)),"test":metric(select(test,ks))}
        path.append(row(active))
        while active:
            candidates=[row([k for k in active if k!=remove]) for remove in active]
            good=[r for r in candidates if r["development"]["n"]>=min_n]
            # If no candidate meets sample criterion, remove the filter that retains most observations.
            best=max(good,key=lambda r:(r["development"]["win_pct"],r["development"]["mean_pct"],r["development"]["n"])) if good else max(candidates,key=lambda r:r["development"]["n"])
            active=best["filters"]; path.append(best)
        valid=[r for r in path if r["development"]["n"]>=min_n]
        chosen=max(valid,key=lambda r:(r["development"]["win_pct"],r["development"]["mean_pct"])) if valid else path[-1]
        scores=[{"threshold":threshold,"development":metric(select(development,keys,threshold)),"test":metric(select(test,keys,threshold))} for threshold in (70,75,80,85,90,95,100)]
        selected=[s for s in scores if s["development"]["n"]>=min_n]
        best_score=max(selected,key=lambda s:(s["development"]["win_pct"],s["development"]["mean_pct"])) if selected else None
        individual=[{"filter":k,"development":metric(select(development,[k])),"test":metric(select(test,[k]))} for k in keys]
        return {"name":label,"eligible":len(x),"baseline_all":metric(df[eligible]),"baseline_eligible":metric(x),"development":metric(development),"test":metric(test),"all":path[0],"ablation":path,"chosen":chosen,"scores":scores,"chosen_score":best_score,"individual":individual}
    r={"frozen_baseline":metric(df),"features_known":{k:int(df[k].notna().sum()) for k in ALL},
       "five_year":study(FEATURES,pd.Series(True,index=df.index),"2021-12-07","five_year_daily_weekly"),
       "h4":study(ALL,df.date>=pd.Timestamp(H4_EVAL),H4_EVAL,"recent_daily_weekly_h4")}
    (OUT/"report.json").write_text(json.dumps(r,indent=2,allow_nan=False),encoding="utf-8")
    print("FILTER_REPORT="+json.dumps(r,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("mode",choices=["scan","aggregate"]); p.add_argument("--shard",type=int,default=0); a=p.parse_args()
    scan(a.shard) if a.mode=="scan" else aggregate()
