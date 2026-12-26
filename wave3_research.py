"""Research only. Confirmed wave-2 structural proxies; no production alerts."""
import argparse, itertools, json, math
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf

OUT=Path("wave3_results")
START="2004-01-01"
EVAL_START="2007-01-01"
END="2026-12-10"  # exclusive; last completed daily bar at most 2026-12-09
SPANS=(2,3,5,8)
ENTRIES=("confirmed","ema","break3","wave1")
EXITS=[f"r{r}_{h}" for r in (1.5,2,3) for h in (20,60)]
FLAGS=("monthly","weekly","weekly_wave","ema_order","ema50_200","convergence","macd_turn","macd_div","fib_deep","volume","relative","h4","impulse_strong","near_entry")
BENCH={"US Stocks":"SPY","US ETFs":"SPY","Greek Stocks":"GREK","Crypto":"BTC-USD","Commodities":"DBC"}
COST=.002
N=16
KEYS=["ticker","market","date","direction","span","entry","origin","wave1","wave2","ratio","risk_pct","impulse_atr","bar","h4_available",*FLAGS,*EXITS,*[k+"_end" for k in EXITS],*[k+"_date" for k in EXITS]]
def download(ticker, interval="1d"):
    start=START if interval=="1d" else "2025-01-01"
    f=yf.download(ticker,start=start,end=END,interval=interval,auto_adjust=True,progress=False,threads=False,timeout=25)
    if isinstance(f.columns,pd.MultiIndex):f.columns=f.columns.get_level_values(0)
    if f.empty:return f
    f=f.dropna(subset=["Open","High","Low","Close"]).sort_index()
    f=f.loc[~f.index.duplicated(keep="last")]
    p=f[["Open","High","Low","Close"]]
    return f.loc[np.isfinite(p).all(axis=1)&(p>0).all(axis=1)&(f.High>=f.Low)]

def averages(f):
    c=f.Close; h=f.High; l=f.Low
    d=pd.DataFrame(index=f.index)
    for n in (8,21):d[f"e{n}"]=c.ewm(span=n,adjust=False,min_periods=n).mean()
    # Historical e200 column and ema50_200 policy IDs retained for compatibility.
    for n in (50,200):d[f"e{n}"]=c.rolling(n).mean()
    d["atr"]=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    macd=c.ewm(span=12,adjust=False,min_periods=26).mean()-c.ewm(span=26,adjust=False,min_periods=26).mean()
    d["macd"]=macd;d["hist"]=macd-macd.ewm(span=9,adjust=False,min_periods=9).mean()
    d["break_high"]=h.shift().rolling(3).max();d["break_low"]=l.shift().rolling(3).min()
    d["slope50"]=d.e50.diff(5);d["slope200"]=d.e200.diff(20)
    gap=(d.e50-d.e200).abs()/c
    d["convergence"]=(gap<gap.shift(10))|(gap<.03)
    if "Volume" in f:
        v=f.Volume; avg=v.shift().rolling(20,min_periods=15).mean()
        d["volume"]=((v>=1.2*avg)&(v>0)).where((v>0)&(avg>0))
    else:d["volume"]=np.nan
    return d

def pivots(f,span):
    """Confirm centered extreme after span future bars; never label at the pivot date."""
    h=f.High.to_numpy();l=f.Low.to_numpy()
    if len(f)<2*span+1:return {}
    hv=np.lib.stride_tricks.sliding_window_view(h,2*span+1)
    lv=np.lib.stride_tricks.sliding_window_view(l,2*span+1)
    hi=(hv[:,span]==hv.max(1))&((hv==hv[:,span,None]).sum(1)==1)
    lo=(lv[:,span]==lv.min(1))&((lv==lv[:,span,None]).sum(1)==1)
    return {int(i+2*span):(1 if hi[i] else -1,int(i+span),float(h[i+span] if hi[i] else l[i+span])) for i in np.flatnonzero(hi^lo)}

def structure(f,span):
    """Snapshot of alternating pivots as available at each bar."""
    p=pivots(f,span);stack=[];c=f.Close.to_numpy();h=f.High.to_numpy();l=f.Low.to_numpy()
    atr=averages(f).atr.to_numpy();active=None
    for i in range(len(f)):
        if i in p:
            q=p[i]
            if stack and stack[-1][0]==q[0]:
                if q[0]*(q[2]-stack[-1][2])>0:stack[-1]=q
            else:stack.append(q)
            if len(stack)>=3:
                z,a,b=stack[-3:];sign=a[0]
                impulse=sign*(a[2]-z[2]);depth=sign*(a[2]-b[2])
                if impulse>0 and np.isfinite(atr[a[1]]) and atr[a[1]]>0 and impulse>=2*atr[a[1]] and .236<=depth/impulse<=.95 and a[1]-z[1]>=span and b[1]-a[1]>=span and b[1]-z[1]<=150:
                    active=(z,a,b,sign,depth/impulse,impulse/atr[a[1]],i)
                else:active=None
        if active is not None:
            z,a,b,sign,ratio,ia,known=active
            extreme=min(l[b[1]:i+1]) if sign==1 else max(h[b[1]:i+1])
            if i-b[1]>40 or sign*(extreme-b[2])<0 or sign*(extreme-z[2])<=0:
                active=None
        yield active

def higher(f,freq):
    # A weekly bar is known the day AFTER Friday; monthly bar the first day of next month.
    if freq=="monthly":
        w=f.resample("MS").agg({"Open":"first","High":"max","Low":"min","Close":"last"}).dropna()
        w.index=w.index+pd.offsets.MonthBegin(1)
    else:
        w=f.resample("W-FRI").agg({"Open":"first","High":"max","Low":"min","Close":"last"}).dropna()
        w.index=w.index+pd.Timedelta(days=1)
    a=averages(w); c=w.Close
    out=pd.DataFrame(index=w.index)
    for sign,side in ((1,"LONG"),(-1,"SHORT")):
        out[side]=((sign*(a.e8-a.e21)>0)&(sign*a.e21.diff()>0)&(sign*(c-a.e21)>0)).where(a.e21.notna())
    if freq=="weekly":
        ss=list(structure(w,2))
        for sign,side in ((1,"LONG"),(-1,"SHORT")):
            out[side+"_wave"]=[bool(q and q[3]==sign) for q in ss]
    return out.reindex(f.index,method="ffill")

def h4(f):
    if f.empty or f.index.tz is None:return None
    c=f.Close.copy();c.index=c.index.tz_convert("UTC")
    g=c.resample("4h",label="right",closed="left")
    c=g.last().loc[g.count()==4].dropna()
    a=c.ewm(span=8,adjust=False,min_periods=8).mean();b=c.ewm(span=21,adjust=False,min_periods=21).mean()
    return pd.DataFrame({"LONG":((a>b)&(a.diff()>0)).where(b.notna()),"SHORT":((a<b)&(a.diff()<0)).where(b.notna())})
def h4_cutoff(date,market):
    d=pd.Timestamp(date).normalize()
    if market.startswith("US "):return (d+pd.Timedelta(hours=16)).tz_localize("America/New_York").tz_convert("UTC")
    if market=="Greek Stocks":return (d+pd.Timedelta(hours=17)).tz_localize("Europe/Athens").tz_convert("UTC")
    if market=="Crypto":return (d+pd.Timedelta(days=1)).tz_localize("UTC")
    return d.tz_localize("UTC")

def outcomes(prices, i, sign, stop):
    # Market entry at next open; skip gaps through stop. Same-bar ambiguity: stop first.
    res={k:np.nan for k in EXITS};res.update({k+"_end":-1 for k in EXITS})
    if i+1>=len(prices):return np.nan,res
    entry=prices[i+1,0];risk=sign*(entry-stop)
    if risk<=0 or stop<=0 or not .003<=risk/entry<=.20:return np.nan,res
    path=prices[i+1:i+61];op,hi,lo,cl=path.T
    adverse=lo if sign==1 else hi;fav=hi if sign==1 else lo
    stop_hits=np.flatnonzero(sign*(adverse-stop)<=0)
    st=int(stop_hits[0]) if len(stop_hits) else 999
    for r in (1.5,2,3):
        target=entry+sign*r*risk
        if target<=0:continue
        hits=np.flatnonzero(sign*(fav-target)>=0);tp=int(hits[0]) if len(hits) else 999
        for hold in (20,60):
            k=f"r{r}_{hold}"
            if st<hold and st<=tp: j=st;px=op[j] if sign*(op[j]-stop)<=0 else stop
            elif tp<hold: j=tp;px=target
            elif len(path)>=hold:j=hold-1;px=cl[j]
            else:continue
            res[k]=sign*(px/entry-1)-COST
            res[k+"_end"]=i+1+j
    return risk/entry,res

def events(f,ticker,market,bench=None,h4f=None):
    if f.index.tz is not None:f=f.copy();f.index=f.index.tz_localize(None)
    if len(f)<250:return []
    d=averages(f);monthly=higher(f,"monthly");weekly=higher(f,"weekly")
    if bench is not None:
        rel=f.Close.pct_change(20,fill_method=None)-bench.reindex(f.index,method="ffill").pct_change(20,fill_method=None)
    else:rel=pd.Series(np.nan,index=f.index)
    c=f.Close.to_numpy();a=d.to_numpy();cols={k:j for j,k in enumerate(d.columns)}
    arr=f[["Open","High","Low","Close"]].to_numpy(float)
    vv=lambda i,k:a[i,cols[k]]
    out=[]; seen=set()
    for span in SPANS:
        for i,q in enumerate(structure(f,span)):
            if not q or f.index[i]<pd.Timestamp(EVAL_START) or i<200:continue
            z,w1,w2,sign,ratio,ia,known=q;side="LONG" if sign==1 else "SHORT"
            if i-known>15 or sign*(c[i]-w2[2])<=0:continue
            atr=vv(i,"atr")
            if not np.isfinite(atr) or atr<=0:continue
            conditions={"confirmed":i==known,"ema":sign*(c[i]-vv(i,"e8"))>0 and sign*(vv(i,"e8")-vv(i-1,"e8"))>0 and sign*(vv(i,"e8")-vv(i,"e21"))>0,"break3":sign*(c[i]-vv(i,"break_high" if sign==1 else "break_low"))>0,"wave1":sign*(c[i]-w1[2])>0}
            for entry,passed in conditions.items():
                key=(span,z[1],w1[1],w2[1],entry)
                if not passed or key in seen:continue
                seen.add(key)
                stop=w2[2]-sign*.15*atr
                risk,res=outcomes(arr,i,sign,stop)
                if not np.isfinite(risk) or not any(np.isfinite(res[k]) for k in EXITS):continue
                h4v=np.nan
                if h4f is not None and f.index[i]>=pd.Timestamp("2025-03-01"):
                    cut=h4_cutoff(f.index[i],market);pos=h4f.index.searchsorted(cut,side="right")-1
                    if pos>=0 and cut-h4f.index[pos]<=pd.Timedelta(days=4):h4v=h4f[side].iloc[pos]
                row=dict(ticker=ticker,market=market,date=f.index[i],direction=side,span=span,entry=entry,origin=z[2],wave1=w1[2],wave2=w2[2],ratio=ratio,risk_pct=risk,impulse_atr=ia,bar=i,h4_available=pd.notna(h4v))
                row.update(monthly=monthly[side].iloc[i],weekly=weekly[side].iloc[i],weekly_wave=weekly[side+"_wave"].iloc[i],
                    ema_order=sign*(vv(i,"e8")-vv(i,"e21"))>0 and sign*(vv(i,"e21")-vv(i,"e50"))>0,
                    ema50_200=sign*(vv(i,"e50")-vv(i,"e200"))>0 and sign*vv(i,"slope200")>0,
                    convergence=bool(vv(i,"convergence")),macd_turn=sign*(vv(i,"hist")-vv(i-1,"hist"))>0,
                    macd_div=sign*(w2[2]-z[2])>0 and sign*(vv(w2[1],"macd")-vv(z[1],"macd"))<0,
                    fib_deep=.5<=ratio<=.786,volume=vv(i,"volume"),relative=(sign*rel.iloc[i]>0) if pd.notna(rel.iloc[i]) else np.nan,h4=h4v,
                    impulse_strong=ia>=4,near_entry=sign*(c[i]-w2[2])<=2*atr)
                row.update(res)
                row.update({k+"_date":f.index[res[k+"_end"]] if res[k+"_end"]>=0 else pd.NaT for k in EXITS});out.append(row)
    return out

def write(rows,coverage):
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(rows,columns=KEYS).to_csv(OUT/"events.csv.gz",index=False,compression="gzip")
    pd.DataFrame(coverage).to_csv(OUT/"coverage.csv",index=False)
def scan(shard,shards):
    universe=json.loads(Path("universe/wide_universe.json").read_text())
    bench={}
    for m,t in BENCH.items():
        try:
            s=download(t).Close
            if s.index.tz is not None:s.index=s.index.tz_localize(None)
            bench[m]=s
        except Exception as e:print("BENCH_MISSING",m,e,flush=True)
    rows=[];coverage=[];items=universe[shard::shards]
    for i,item in enumerate(items,1):
        t=item["ticker"];m=item["market"]
        try:
            f=download(t)
            if len(f)<250:raise ValueError("insufficient daily data")
            h=None
            try:h=h4(download(t,"1h"))
            except Exception as ex:print("H4_MISSING",t,str(ex)[:100],flush=True)
            es=events(f,t,m,bench.get(m),h);rows.extend(es)
            coverage.append(dict(ticker=t,market=m,status="ok",bars=len(f),first=str(f.index[0]),last=str(f.index[-1]),events=len(es),h4=bool(h is not None and not h.empty)))
        except Exception as e:coverage.append(dict(ticker=t,market=m,status="error",error=str(e),events=0))
        if i%10==0 or i==len(items):
            print("WAVE_PROGRESS",shard,i,len(items),len(rows),flush=True)
    write(rows,coverage)

def stat(x,risk=None):
    x=np.asarray(x,float);valid=np.isfinite(x);x=x[valid];n=len(x)
    if not n:return dict(n=0,wins=0,win_pct=None,mean_pct=None,pf=None,mean_r=None)
    pos=x[x>0].sum();neg=-x[x<0].sum()
    return dict(n=n,wins=int((x>0).sum()),win_pct=round(100*(x>0).mean(),3),mean_pct=round(100*x.mean(),5),pf=round(float(pos/neg),4) if neg>0 else None,mean_r=round(float(np.mean(x/np.asarray(risk)[valid])),5) if risk is not None else None)

def rank(q):
    a,b=q["train"],q["validation"]
    return (min(a["win_pct"],b["win_pct"]),min(a["mean_r"],b["mean_r"]),b["n"])
def adequate(q):
    return q["mean_pct"] is not None and q["mean_pct"]>0 and (q["pf"] or 0)>=1.2 and q["mean_r"]>0

def aggregate(shards):
    parts=sorted(Path("wave_parts").glob("wave-shard-*"))
    if len(parts)!=shards:raise ValueError("Missing shards")
    coverage=pd.concat([pd.read_csv(x/"coverage.csv") for x in parts],ignore_index=True)
    total=len(json.loads(Path("universe/wide_universe.json").read_text()))
    if len(coverage)!=total or coverage.ticker.nunique()!=total:raise ValueError("Universe coverage mismatch")
    df=pd.concat([pd.read_csv(x/"events.csv.gz",parse_dates=["date",*[k+"_date" for k in EXITS]]) for x in parts],ignore_index=True)
    if df.empty:raise ValueError("No wave events")
    for k in FLAGS:
        df[k]=df[k].map(lambda v: str(v).lower() in ("true","1","1.0"))
    for k in EXITS:df[k]=pd.to_numeric(df[k],errors="coerce")
    df=df.sort_values(["ticker","date","span","entry"]).reset_index(drop=True)
    combos=[()]
    base=[k for k in FLAGS if k!="h4"]
    combos+=list(itertools.combinations(base,1))+list(itertools.combinations(base,2))
    combos += [("monthly","weekly","ema_order"),("monthly","weekly","weekly_wave"),("weekly","ema50_200","macd_turn"),("weekly","fib_deep","macd_div"),("weekly","impulse_strong","near_entry"),("monthly","weekly","ema50_200","macd_turn"),("weekly","volume","relative"),("monthly","weekly","ema_order","fib_deep"),("weekly","macd_div","convergence"),("weekly","macd_turn","near_entry")]
    hcombos=[("h4",)]+[("h4",k) for k in base]+[("h4","monthly","weekly"),("h4","weekly","macd_turn"),("h4","weekly","ema_order"),("h4","weekly","fib_deep")]
    rows=[];tested=0;h4tested=0
    bounds=[("2007-01-01","2016-01-01"),("2016-01-01","2021-01-01"),("2021-01-01",END)]
    hb=[("2025-03-01","2025-07-01"),("2025-07-01","2026-01-01"),("2026-01-01",END)]
    # Only trades fully closed inside their respective period contribute. No boundary leakage.
    for (span,entry),f in df.groupby(["span","entry"],sort=True):
        f=f.reset_index(drop=True);n=len(f);dates=f.date.to_numpy(dtype="datetime64[ns]");risk=f.risk_pct.to_numpy(float)
        ret=f[EXITS].to_numpy(float)
        ed=f[[k+"_date" for k in EXITS]].to_numpy(dtype="datetime64[ns]")
        flags=f[list(FLAGS)].to_numpy(bool);lookup={k:i for i,k in enumerate(FLAGS)}
        gates={"all":np.ones(n,bool)}
        for side in ("LONG","SHORT"):gates[side]=(f.direction==side).to_numpy()
        for market in sorted(f.market.unique()):
            g=(f.market==market).to_numpy();gates[market]=g
            for side in ("LONG","SHORT"):gates[market+"/"+side]=g&gates[side]
        for is_h,cs,bd,minn in [(False,combos,bounds,(200,100)),(True,hcombos,hb,(75,50))]:
            labels=[" & ".join(c) or "none" for c in cs]
            m=np.stack([flags[:,[lookup[k] for k in c]].all(1) if c else np.ones(n,bool) for c in cs])
            if is_h:m &= f.h4_available.to_numpy(bool)[None,:]
            packs=[]
            for lo,hi in bd:
                si=(dates>=np.datetime64(lo))&(dates<np.datetime64(hi))
                v=np.isfinite(ret)&(ed<np.datetime64(hi))&si[:,None]
                rr=np.where(v,ret,0);rnorm=rr/risk[:,None]
                pack=np.concatenate([v,v&(rr>0),rr,np.maximum(rr,0),np.maximum(-rr,0),rnorm],axis=1).astype(np.float32)
                packs.append((si,pack))
            for gate,g in gates.items():
                ix=[np.flatnonzero(g&p[0]) for p in packs]
                if len(ix[0])<minn[0] or len(ix[1])<minn[1]:continue
                keep=np.flatnonzero((m[:,ix[0]].sum(1)>=minn[0])&(m[:,ix[1]].sum(1)>=minn[1]))
                if not len(keep):continue
                aa,bb,cc=[m[keep][:,j].astype(np.float32)@p[1][j] for j,p in zip(ix,packs)]
                M=len(EXITS)
                def fast(v,j):
                    n,w,total,pos,neg,r=[float(v[j+M*k]) for k in range(6)]
                    return dict(n=int(round(n)),wins=int(round(w)),win_pct=round(100*w/n,3) if n else None,mean_pct=round(100*total/n,5) if n else None,pf=round(pos/neg,4) if neg>0 else None,mean_r=round(r/n,5) if n else None)
                for k,ci in enumerate(keep):
                    for j,ex in enumerate(EXITS):
                        if aa[k,j]<minn[0] or bb[k,j]<minn[1]:continue
                        if is_h:h4tested+=1
                        else:tested+=1
                        a,b=fast(aa[k],j),fast(bb[k],j)
                        if not adequate(a) or not adequate(b):continue
                        rows.append(dict(span=int(span),entry=entry,gate=gate,filters=labels[ci],exit=ex,h4_study=is_h,train=a,validation=b,test=fast(cc[k],j)))
        print("WAVE_GROUP",span,entry,n,"tested",tested,"h4",h4tested,flush=True)
    daily=sorted([q for q in rows if not q["h4_study"]], key=rank, reverse=True)
    intra=sorted([q for q in rows if q["h4_study"]],key=rank,reverse=True)
    def robust(q):return min(q["train"]["win_pct"],q["validation"]["win_pct"])>=75 and q["test"]["n"]>=100 and q["test"]["win_pct"]>=75 and adequate(q["test"])
    def subset(q):
        f=df[(df.span==q["span"])&(df.entry==q["entry"])]
        gate=q["gate"]
        if gate in ("LONG","SHORT"):f=f[f.direction==gate]
        elif gate!="all":
            g=gate.split("/");f=f[f.market==g[0]]
            if len(g)>1:f=f[f.direction==g[1]]
        if q["filters"]!="none":f=f[f[q["filters"].split(" & ")].all(axis=1)]
        return f
    def detail(q):
        f=subset(q);ex=q["exit"];bd=hb if q["h4_study"] else bounds
        f=f[(f.date>=bd[2][0])&(f.date<bd[2][1])&(f[ex+"_date"]<bd[2][1])&f[ex].notna()]
        # Remove overlapping positions in each ticker, first-come first-served.
        keep=[];until={}
        for i,row in f.sort_values(["ticker","bar"]).iterrows():
            if row.bar<=until.get(row.ticker,-1):continue
            keep.append(i);until[row.ticker]=row[ex+"_end"]
        g=f.loc[keep]
        return dict(cost_stress={str(c):stat(f[ex]-(c-COST),f.risk_pct) for c in (.002,.003,.004,.006)},nonoverlap=stat(g[ex],g.risk_pct),
            yearly={str(y):stat(z[ex],z.risk_pct) for y,z in g.groupby(g.date.dt.year)},tickers=int(g.ticker.nunique()))
    # Selection is by training/validation, never by test outcome.
    best=daily[0] if daily else None;besth=intra[0] if intra else None
    by={}
    for q in daily:
        if q["gate"] not in by:by[q["gate"]]=q
    report=dict(requested=total,usable=int((coverage.status=="ok").sum()),with_events=int((coverage.events.fillna(0)>0).sum()),events=len(df),first=str(df.date.min().date()),last=str(df.date.max().date()),
        market_coverage=coverage.groupby(["market","status"]).size().unstack(fill_value=0).to_dict("index"),event_by_market={k:int(v) for k,v in df.groupby("market").size().items()},
        splits=bounds,h4_splits=hb,h4_available=int(df.h4_available.sum()),tested=tested,h4_tested=h4tested,qualified=len(daily),h4_qualified=len(intra),robust_75_count=sum(robust(q) for q in daily),
        best=best,best_detail=detail(best) if best else None,best_h4=besth,best_h4_detail=detail(besth) if besth else None,best_by_gate=by,top_daily=daily[:10],top_h4=intra[:5])
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT/"events.csv.gz",index=False,compression="gzip");coverage.to_csv(OUT/"coverage.csv",index=False)
    pd.DataFrame(rows).to_csv(OUT/"candidates.csv.gz",index=False,compression="gzip")
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("WAVE_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["scan","aggregate"]);p.add_argument("--shard",type=int,default=0);p.add_argument("--shards",type=int,default=N);a=p.parse_args()
    scan(a.shard,a.shards) if a.mode=="scan" else aggregate(a.shards)
