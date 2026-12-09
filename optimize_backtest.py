"""Broad research of filter combinations, regimes, and executable exits; never modifies live signals."""
import argparse, itertools, json, os
from pathlib import Path
import numpy as np
import pandas as pd
import filter_backtest as fb

N=16
COST=.002
OUT=Path("opt_results")
OLD=fb.ALL
NEW=["trend_align","regime_align","ma200_convergence","adx25","volume150","rsi_momentum","macd_cross","macd_div","elliott2","elliott5","breakout20","volatility"]
FLAGS=OLD+NEW
FIXED=[5,10,20,60]
# Include deliberately asymmetric exits for diagnostics, never qualify them as balanced.
PAIRS=[(.5,2),(.75,1.5),(1,1),(1,1.5),(1.5,1),(1.5,1.5),(2,1),(2,1.5),(2,2),(3,1.5),(3,2)]
EXITS={"fixed_"+str(h):("fixed",h,0,0) for h in FIXED}
for target,stop in PAIRS:
    for h in (20,60):
        EXITS[f"tp{target}_sl{stop}_{h}"]=("bracket",h,target,stop)
EXITS["trail_2_20"]=("trail",20,0,2)
EXITS["trail_2_60"]=("trail",60,0,2)
EXITS["trail_3_60"]=("trail",60,0,3)

def pivot_flags(f,span,hist,atr):
    hi,lo,c=f.High.to_numpy(),f.Low.to_numpy(),f.Close.to_numpy()
    a=atr.to_numpy(); mom=hist.to_numpy()
    piv=[]; lows=[]; highs=[]
    ell=np.zeros((len(f),2),bool); div=ell.copy()
    for i in range(2*span,len(f)):
        j=i-span
        ph=hi[j]>max(np.r_[hi[j-span:j],hi[j+1:j+span+1]])
        pl=lo[j]<min(np.r_[lo[j-span:j],lo[j+1:j+span+1]])
        if ph!=pl:
            kind=1 if ph else -1; price=hi[j] if ph else lo[j]
            target=highs if ph else lows; target.append((j,price,mom[j]))
            if piv and piv[-1][0]==kind:
                if kind*(price-piv[-1][2])>0:piv[-1]=(kind,j,price)
            else:piv.append((kind,j,price))
        if len(piv)>=3:
            p0,p1,p2=piv[-3:]; sign=p1[0]; impulse=sign*(p1[2]-p0[2])
            if impulse>0 and i-p2[1]<=40 and p2[1]-p0[1]<=100:
                ratio=sign*(p1[2]-p2[2])/impulse
                extreme=min(lo[p2[1]:i+1]) if sign==1 else max(hi[p2[1]:i+1])
                ell[i,int(sign==-1)]=bool(np.isfinite(a[p1[1]]) and impulse>=1.5*a[p1[1]] and .382<=ratio<=.886 and sign*(extreme-p0[2])>0 and sign*(c[i]-p2[2])>0)
        if len(lows)>=2:
            u,v=lows[-2:]; div[i,0]=i-v[0]<=15 and v[1]<u[1] and v[2]>u[2]
        if len(highs)>=2:
            u,v=highs[-2:]; div[i,1]=i-v[0]<=15 and v[1]>u[1] and v[2]<u[2]
    return ell,div

def calc_features(f,bench):
    f=f.copy()
    if f.index.tz is not None:f.index=f.index.tz_localize(None)
    c,h,l=f.Close,f.High,f.Low
    e8=c.ewm(span=8,adjust=False).mean(); e21=c.ewm(span=21,adjust=False).mean()
    s50=c.rolling(50).mean(); e200=c.ewm(span=200,adjust=False,min_periods=200).mean()
    tr=pd.concat([h-l,(h-c.shift()).abs(),(l-c.shift()).abs()],axis=1).max(axis=1)
    atr=tr.ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    up=h.diff(); down=-l.diff()
    p=up.where((up>down)&(up>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    m=down.where((down>up)&(down>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    adx=(100*(p-m).abs()/(p+m).replace(0,np.nan)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    delta=c.diff(); g=delta.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean(); loss=(-delta.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100-100/(1+g/loss.replace(0,np.nan))
    macd=c.ewm(span=12,adjust=False).mean()-c.ewm(span=26,adjust=False).mean()
    hist=macd-macd.ewm(span=9,adjust=False).mean()
    d=pd.DataFrame(index=f.index); d["atr_value"]=atr
    d["trend_align_long"]=(c>e200)&(e200.diff(20)>0); d["trend_align_short"]=(c<e200)&(e200.diff(20)<0)
    d["asset_regime"]=np.where(d.trend_align_long,"bull",np.where(d.trend_align_short,"bear","range"))
    b=c if bench is None else bench.reindex(c.index,method="ffill")
    be=b.ewm(span=200,adjust=False,min_periods=200).mean()
    d["regime_align_long"]=(b>be)&(be.diff(20)>0)
    d["regime_align_short"]=(b<be)&(be.diff(20)<0)
    d["regime"]=np.where(d.regime_align_long,"bull",np.where(d.regime_align_short,"bear","range"))
    gap=(s50-e200).abs()/c
    d["ma200_convergence"]=(gap<=.03)|(gap<gap.shift(10))
    d["adx25"]=adx>=25
    if "Volume" in f:
        v=f.Volume; avg=v.shift().rolling(20,min_periods=15).mean()
        d["volume150"]=((v>=1.5*avg)&(v>0)).where((v>0)&(avg>0))
    else:d["volume150"]=np.nan
    d["rsi_momentum_long"]=(rsi>=50)&(rsi<=70)&(rsi.diff()>0)
    d["rsi_momentum_short"]=(rsi<=50)&(rsi>=30)&(rsi.diff()<0)
    d["macd_cross_long"]=((hist>0)&(hist.shift()<=0)).rolling(3).max().fillna(0).astype(bool)
    d["macd_cross_short"]=((hist<0)&(hist.shift()>=0)).rolling(3).max().fillna(0).astype(bool)
    for span in (2,5):
        e,div=pivot_flags(f,span,hist,atr)
        d[f"elliott{span}_long"]=e[:,0]; d[f"elliott{span}_short"]=e[:,1]
        if span==5:d["macd_div_long"]=div[:,0];d["macd_div_short"]=div[:,1]
    d["breakout20_long"]=c>h.shift().rolling(20).max(); d["breakout20_short"]=c<l.shift().rolling(20).min()
    av=atr/c
    d["volatility"]=(av>=av.shift().rolling(100,min_periods=50).quantile(.2))&(av<=av.shift().rolling(100,min_periods=50).quantile(.8))
    return f,d

def exit_returns(f,i,sign,atr):
    result={k:np.nan for k in EXITS}
    if i+1>=len(f) or not np.isfinite(atr) or atr<=0:return result
    entry=float(f.Open.iloc[i+1])
    if not np.isfinite(entry) or entry<=0:return result
    a=f.iloc[i+1:i+61][["Open","High","Low","Close"]].to_numpy(dtype=float)
    if not np.isfinite(a).all():return result
    for name,(mode,h,target,stop) in EXITS.items():
        path=a[:h]
        if mode=="fixed":
            if len(path)==h:result[name]=sign*(path[-1,3]/entry-1)-COST
            continue
        level=entry-sign*stop*atr
        take=entry+sign*target*atr
        best=entry
        if level<=0 or (mode=="bracket" and take<=0):continue
        for op,hi,lo,cl in path:
            worst=lo if sign==1 else hi
            favorable=hi if sign==1 else lo
            # Open gap stop: use open; same-bar ambiguity: stop first.
            if sign*(op-level)<=0:
                result[name]=sign*(op/entry-1)-COST;break
            if sign*(worst-level)<=0:
                result[name]=sign*(level/entry-1)-COST;break
            if mode=="bracket" and sign*(favorable-take)>=0:
                result[name]=sign*(take/entry-1)-COST;break
            if mode=="trail":
                best=max(best,favorable) if sign==1 else min(best,favorable)
                level=best-sign*stop*atr
        else:
            if len(path)==h:result[name]=sign*(path[-1,3]/entry-1)-COST
    return result

def scan(shard):
    ev=pd.read_csv("frozen/features.csv",parse_dates=["date","entry_date","exit_date"])
    tickers=sorted(ev.ticker.unique())[shard::N]
    benches={}
    for market,t in fb.BENCH.items():
        try:
            b=fb.download(t).Close
            if b.index.tz is not None:b.index=b.index.tz_localize(None)
            benches[market]=b
        except Exception as exc:print("Benchmark missing",market,exc,flush=True)
    records=[];errors=[]
    OUT.mkdir(exist_ok=True)
    for n,t in enumerate(tickers,1):
        sub=ev[ev.ticker==t];market=sub.market.iloc[0]
        try:
            f,d=calc_features(fb.download(t),benches.get(market))
            for _,r in sub.iterrows():
                row=r.to_dict()
                day=r.date.normalize();side="long" if r.alert.startswith("LONG") else "short"
                if day in d.index:
                    a=d.loc[day]
                    for name in NEW:row[name]=a[name+"_"+side] if name+"_"+side in a.index else a[name]
                    row["regime"]=a.regime;row["asset_regime"]=a.asset_regime
                    row.update(exit_returns(f,f.index.get_loc(day),1 if side=="long" else -1,a.atr_value))
                else:row.update({k:np.nan for k in NEW+list(EXITS)+["regime","asset_regime"]})
                records.append(row)
        except Exception as exc:
            errors.append({"ticker":t,"error":str(exc)})
            for _,r in sub.iterrows():records.append({**r.to_dict(),**{k:np.nan for k in NEW+list(EXITS)+["regime","asset_regime"]}})
        if n%10==0 or n==len(tickers):
            pd.DataFrame(records).to_csv(OUT/"data.csv",index=False)
            pd.DataFrame(errors,columns=["ticker","error"]).to_csv(OUT/"errors.csv",index=False)
            print(f"OPT_PROGRESS {shard} {n}/{len(tickers)} rows={len(records)}",flush=True)

def aggregate():
    parts=sorted(Path("opt_parts").glob("opt-shard-*"))
    if len(parts)!=N:raise RuntimeError("Missing shards")
    df=pd.concat([pd.read_csv(x/"data.csv",parse_dates=["date","exit_date"]) for x in parts],ignore_index=True)
    baseline=pd.read_csv("frozen/features.csv")
    if len(df)!=len(baseline) or df.duplicated(["ticker","date","alert"]).any():raise RuntimeError("Signal sample mismatch")
    for k in FLAGS:
        df[k]=df[k].map(lambda v:1.0 if str(v).lower() in ("true","1","1.0") else 0.0 if str(v).lower() in ("false","0","0.0") else np.nan)
    df["direction"]=df.alert.str.split().str[0]
    # Purge the final 90 calendar days of each development interval for all exit horizons.
    # This leaves 60 trading sessions of separation before the next date block.
    dates=df.date
    splits=[(dates<pd.Timestamp("2023-10-01")).to_numpy(),
            ((dates>=pd.Timestamp("2024-01-01"))&(dates<pd.Timestamp("2025-10-01"))).to_numpy(),
            (dates>=pd.Timestamp("2026-01-01")).to_numpy()]
    names=list(EXITS)
    ret=df[names].to_numpy(dtype=float)
    valid=np.isfinite(ret)
    r=np.where(valid,ret,0)
    win=(r>0)&valid
    # Candidate filters: every singleton/pair, all triplets of central filters,
    # original full/ablation groups, original weighted scores, and a fitted ranking score.
    masks={"none":np.ones(len(df),bool)}
    flags=df[FLAGS].eq(1).to_numpy()
    for n in (1,2):
        for ks in itertools.combinations(range(len(FLAGS)),n):
            masks[" & ".join(FLAGS[k] for k in ks)]=flags[:,ks].all(axis=1)
    core=["weekly","ma","ema200","elliott","fib","breakout","macd_rsi","adx","volume","atr","relative","h4"]
    for ks in itertools.combinations(core,3):
        masks[" & ".join(ks)]=df[list(ks)].eq(1).all(axis=1).to_numpy()
    for ks in (core,core[:-1],["weekly","elliott","fib","breakout","macd_rsi","atr"],["weekly","ma","ema200","breakout","macd_rsi","h4"],["regime_align","trend_align","adx25","volume150"],["elliott2","macd_div","breakout"],["elliott5","macd_div","breakout"],["weekly","regime_align","h4","breakout"]):
        masks[" & ".join(ks)]=df[ks].eq(1).all(axis=1).to_numpy()
    for ks in (OLD,OLD[:-1],FLAGS):
        weights=np.array([fb.WEIGHTS.get(k,5) for k in ks])
        values=df[ks].to_numpy(); score=np.nansum(values*weights,axis=1)/weights.sum()*100
        for t in (60,70,75,80,85,90,95,100):
            masks[f"score_{len(ks)}_{t}"]=(score>=t)&np.isfinite(values).all(axis=1)
    # Regularized logistic ranking fitted exclusively on training block, with missingness and market/direction.
    x=df[FLAGS].fillna(0).to_numpy(dtype=float)
    missing=df[FLAGS].isna().to_numpy(dtype=float)
    categories=pd.get_dummies(df[["market","direction","regime"]],dtype=float).to_numpy()
    x=np.column_stack([np.ones(len(df)),x,missing,categories,x*(df.direction=="LONG").to_numpy()[:,None]])
    y=(df.net_return>0).to_numpy(dtype=float)
    train=splits[0];w=np.zeros(x.shape[1])
    for _ in range(300):
        p=1/(1+np.exp(-np.clip(x[train]@w,-30,30)))
        grad=x[train].T@(p-y[train])/train.sum()+.02*np.r_[0,w[1:]]
        w-=.2*grad
    probability=1/(1+np.exp(-np.clip(x@w,-30,30)))
    for t in (.5,.525,.55,.575,.6,.625,.65,.7,.75):
        masks[f"logistic_{t}"]=probability>=t
    gates={"all":np.ones(len(df),bool)}
    for side in ("LONG","SHORT"):
        gates[side]=(df.direction==side).to_numpy()
    for market in sorted(df.market.unique()):
        gates[market]=(df.market==market).to_numpy()
        for side in ("LONG","SHORT"):gates[f"{market}/{side}"]=gates[market]&gates[side]
    for regime in ("bull","bear","range"):
        gates[f"regime={regime}"]=(df.regime==regime).to_numpy()
        for side in ("LONG","SHORT"):gates[f"regime={regime}/{side}"]=gates[f"regime={regime}"]&gates[side]
    for regime in ("bull","bear","range"):
        gates[f"asset={regime}"]=(df.asset_regime==regime).to_numpy()
        for side in ("LONG","SHORT"):gates[f"asset={regime}/{side}"]=gates[f"asset={regime}"]&gates[side]
    # Vectorized summaries: count, wins, sum, positive sum, absolute negative sum.
    packed=np.concatenate([valid.astype(np.float32),win.astype(np.float32),r.astype(np.float32),np.maximum(r,0).astype(np.float32),np.maximum(-r,0).astype(np.float32)],axis=1)
    mnames=list(masks); matrix=np.stack(list(masks.values())).astype(np.float32)
    candidates=[]; diagnostics=[]; tested=0; target_dev=0
    M=len(names)
    balanced=np.array([EXITS[k][0]!="bracket" or EXITS[k][2]>=EXITS[k][3] for k in names])
    def stat(a,j):
        n,wins,total,pplus,pminus=[float(a[j+M*k]) for k in range(5)]
        return {"n":int(round(n)),"wins":int(round(wins)),"win_pct":round(100*wins/n,3) if n else None,"mean_pct":round(100*total/n,4) if n else None,"profit_factor":round(pplus/pminus,4) if pminus>0 else None}
    def rank(row):return (min(row["train"]["win_pct"],row["validation"]["win_pct"]),min(row["train"]["mean_pct"],row["validation"]["mean_pct"]),row["validation"]["n"])
    for gate,g in gates.items():
        indices=[np.flatnonzero(g&s) for s in splits]
        if len(indices[0])<100 or len(indices[1])<75:continue
        # prune filters before exit comparisons using counts, avoiding small-sample winners
        train_mask=matrix[:,indices[0]];val_mask=matrix[:,indices[1]]
        keep=(train_mask.sum(axis=1)>=100)&(val_mask.sum(axis=1)>=75)
        ix=np.flatnonzero(keep)
        if not len(ix):continue
        a=train_mask[ix]@packed[indices[0]]
        b=val_mask[ix]@packed[indices[1]]
        c=matrix[ix][:,indices[2]]@packed[indices[2]]
        for k,mi in enumerate(ix):
            for j in range(M):
                if a[k,j]<100 or b[k,j]<75:continue
                tested+=1
                aa,bb=stat(a[k],j),stat(b[k],j)
                if aa["win_pct"]>=75 and bb["win_pct"]>=75:target_dev+=1
                if aa["mean_pct"]<=0 or bb["mean_pct"]<=0:continue
                if (aa["profit_factor"] or 0)<1.1 or (bb["profit_factor"] or 0)<1.1:continue
                item={"gate":gate,"filter":mnames[mi],"exit":names[j],"balanced":bool(balanced[j]),"train":aa,"validation":bb,"test":stat(c[k],j)}
                (candidates if balanced[j] else diagnostics).append(item)
        print("OPT_GATE",gate,"tested",tested,"qualified",len(candidates),flush=True)
    candidates.sort(key=rank,reverse=True);diagnostics.sort(key=rank,reverse=True)
    def by_gate(items):
        res={}
        for row in items:
            if row["gate"] not in res:res[row["gate"]]=row
        return res
    best=candidates[0] if candidates else None
    d_best=diagnostics[0] if diagnostics else None
    # Exploratory count only, not selecting retrospectively on 2026 performance.
    robust=[x for x in candidates if min(x["train"]["win_pct"],x["validation"]["win_pct"])>=75 and x["test"]["n"]>=50 and x["test"]["win_pct"]>=75 and x["test"]["mean_pct"]>0 and (x["test"]["profit_factor"] or 0)>=1.1]
    baseline_metrics={}
    for i,label in enumerate(("train","validation","test")):
        ix=splits[i]
        rr=df.loc[ix,"net_return"].to_numpy()
        baseline_metrics[label]={"n":len(rr),"win_pct":round(100*(rr>0).mean(),3),"mean_pct":round(100*rr.mean(),4)}
    # Check that independently downloaded close-to-close outcomes reproduce frozen results.
    paired=np.isfinite(df.fixed_20)&np.isfinite(df.net_return)
    diff=(df.loc[paired,"fixed_20"]-df.loc[paired,"net_return"]).abs()
    report={"baseline":baseline_metrics,"signals":len(df),"masks":len(masks),"gates":len(gates),"exit_variants":len(names),"tested":tested,"qualified_balanced":len(candidates),"qualified_asymmetric":len(diagnostics),"development_target_count":target_dev,"robust_75_count":len(robust),"best":best,"asymmetric_best":d_best,"best_by_gate":by_gate(candidates),"top_balanced":candidates[:10],"top_asymmetric":diagnostics[:5],"coverage":{k:int(df[k].notna().sum()) for k in FLAGS},"reproduction":{"n":int(paired.sum()),"within_0_1pct":int((diff<=.001).sum()),"median_abs_diff":float(diff.median()) if len(diff) else None}}
    OUT.mkdir(exist_ok=True)
    df.to_csv(OUT/"data.csv",index=False)
    pd.DataFrame(candidates+diagnostics).to_csv(OUT/"qualified_candidates.csv",index=False)
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("OPT_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["scan","aggregate"]);p.add_argument("--shard",type=int,default=0);a=p.parse_args()
    scan(a.shard) if a.mode=="scan" else aggregate()
