"""Frozen historical leader routing for PAPER ONLY. No orders, Telegram or production changes."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_paper as legacy
import wave3_research as w
import wave3_asset_profiles as p
import wave3_subwaves as sub
FREEZE=pd.Timestamp("2026-12-10")
OUT=Path("champion_paper")
def candidate_signals(f,t,market,q,refs):
    d=w.averages(f);weekly=w.higher(f,"weekly");monthly=w.higher(f,"monthly")
    c=f.Close.to_numpy();seen=set();rows=[]
    flags=q["filters"];extra=set(flags)&set(p.MARKETS[market])
    profile=p.feature_frame(f,market,t,refs) if extra else None
    if "h4" in flags or "relative" in flags:raise ValueError("unsupported cross-market original timing")
    for i,st in enumerate(w.structure(f,q["span"])):
        if not st or i<200 or f.index[i]<pd.Timestamp(w.EVAL_START):continue
        z,a,b,sign,ratio,ia,known=st;side="LONG" if sign==1 else "SHORT";atr=d.atr.iloc[i]
        if i-known>15 or sign*(c[i]-b[2])<=0 or not np.isfinite(atr) or atr<=0:continue
        v=lambda k,j=i:d[k].iloc[j]
        conditions={"confirmed":i==known,"ema":sign*(c[i]-v("e8"))>0 and sign*(v("e8")-v("e8",i-1))>0 and sign*(v("e8")-v("e21"))>0,
          "break3":sign*(c[i]-v("break_high" if sign==1 else "break_low"))>0,"wave1":sign*(c[i]-a[2])>0}
        key=(z[1],a[1],b[1])
        if not conditions[q["entry"]] or key in seen:continue
        seen.add(key)
        if f.index[i]<=FREEZE or q["side"] not in ("both",side):continue
        vals=dict(monthly=monthly[side].iloc[i],weekly=weekly[side].iloc[i],weekly_wave=weekly[side+"_wave"].iloc[i],
          ema_order=sign*(v("e8")-v("e21"))>0 and sign*(v("e21")-v("e50"))>0,
          ema50_200=sign*(v("e50")-v("e200"))>0 and sign*v("slope200")>0,
          convergence=v("convergence"),macd_turn=sign*(v("hist")-v("hist",i-1))>0,
          macd_div=sign*(b[2]-z[2])>0 and sign*(v("macd",b[1])-v("macd",z[1]))<0,
          fib_deep=.5<=ratio<=.786,volume=v("volume"),relative=False,h4=False,impulse_strong=ia>=4,near_entry=sign*(c[i]-b[2])<=2*atr)
        vals={k:bool(x) if pd.notna(x) else False for k,x in vals.items()}
        if profile is not None:vals.update({k:bool(profile[k+"_"+side].iloc[i]) for k in extra})
        if any(k in vals and not vals[k] for k in flags):continue
        stop=b[2]-sign*.15*atr
        rows.append(dict(ticker=t,market=market,date=f.index[i],direction=side,span=q["span"],entry=q["entry"],bar=i,origin=z[2],wave1=a[2],wave2=b[2],ratio=ratio,risk_pct=sign*(c[i]-stop)/c[i],stop=stop,**vals))
    if not rows:return pd.DataFrame()
    g=pd.DataFrame(rows)
    nested=set(flags)&set(sub.NEW) or any(k.startswith("score_") for k in flags)
    if nested:
        z=sub.nested(f,g)
        g=g.merge(z,on=["ticker","date","span","entry"],how="inner",validate="one_to_one")
        for k in flags:
            if k.startswith("score_"):g[k]=g.quality>=int(k.split("_")[1])
    if not set(flags)<=set(g.columns):raise ValueError("unsupported flags: "+str(set(flags)-set(g.columns)))
    return g[g[flags].all(axis=1)] if flags else g
def watch(f,t,market,q,refs):
    g=candidate_signals(f,t,market,q,refs)
    if g.empty:return []
    prices=f[["Open","High","Low","Close"]].to_numpy(float)
    target_r=float(q["exit"].split("_")[0][1:]);last=-1;rows=[]
    for r in g.sort_values("bar").itertuples():
        i=r.bar;sign=1 if r.direction=="LONG" else -1;stop=r.stop
        row=dict(ticker=t,market=market,signal_date=r.date,direction=r.direction,stop=stop,status="pending_entry")
        if i<=last:row["status"]="skipped_overlap";rows.append(row);continue
        if i+1>=len(f):rows.append(row);continue
        px=prices[i+1,0];risk=sign*(px-stop);target=px+sign*target_r*risk
        row.update(entry_date=f.index[i+1],entry_price=px,target=target)
        if risk<=0 or min(stop,target)<=0 or not .003<=risk/px<=.20:
            row["status"]="cancelled_gap_or_risk";rows.append(row);continue
        _,res=w.outcomes(prices,i,sign,stop);ex=q["exit"];j=res[ex+"_end"]
        if j<0:row["status"]="open";last=len(f)-1
        else:row.update(status="closed",exit_date=f.index[j],net_pct=100*(res[ex]-(.003-w.COST)));last=j
        rows.append(row)
    return rows
def main(market,shard,shards,limit):
    config=json.loads(Path("champion_policies.json").read_text())
    policy=config["markets"][market];rules=policy["paper_rules"]
    items=[x for x in json.loads(Path("universe/wide_universe.json").read_text()) if x["market"]==market][shard::shards]
    if limit:items=items[:limit]
    end=pd.Timestamp.now(tz="UTC").date().isoformat()
    rows=[];coverage=[];refs={}
    if rules:
        for k,t in p.REFS.items():
            try:
                f=legacy.download(t,end)
                if len(f)>=250:refs[k]=f.Close
            except Exception as e:print("REF_ERROR",k,str(e),flush=True)
        for i,item in enumerate(items,1):
            t=item["ticker"]
            try:
                f=legacy.download(t,end)
                if len(f)<250:raise ValueError("insufficient data")
                for name,q in rules.items():
                    try:
                        rows.extend(dict(policy=name,**x) for x in watch(f,t,market,q,refs))
                        coverage.append(dict(ticker=t,policy=name,status="ok"))
                    except Exception as e:coverage.append(dict(ticker=t,policy=name,status="error",error=str(e)))
            except Exception as e:
                for name in rules:coverage.append(dict(ticker=t,policy=name,status="error",error=str(e)))
            if i%20==0:print("CHAMPION_PAPER",market,shard,i,flush=True)
    OUT.mkdir(exist_ok=True)
    df=pd.DataFrame(rows,columns=["policy","ticker","market","signal_date","direction","stop","status","entry_date","entry_price","target","exit_date","net_pct"])
    df.to_csv(OUT/"signals.csv",index=False);pd.DataFrame(coverage,columns=["policy","ticker","status","error"]).to_csv(OUT/"coverage.csv",index=False)
    results={}
    for name in rules:
        g=df[df.policy==name];closed=g[g.status=="closed"];cv=[x for x in coverage if x["policy"]==name]
        results[name]=dict(requested=len(items),usable=sum(x["status"]=="ok" for x in cv),closed=len(closed),wins=int((closed.net_pct>0).sum()),counts={k:int(v) for k,v in g.status.value_counts().items()})
    report=dict(market=market,freeze=str(FREEZE.date()),end_exclusive=end,requested=len(items),results=results)
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("CHAMPION_PAPER_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("market",choices=p.MARKETS);a.add_argument("--shard",type=int,default=0);a.add_argument("--shards",type=int,default=1);a.add_argument("--limit",type=int,default=0);x=a.parse_args();main(x.market,x.shard,x.shards,x.limit)
