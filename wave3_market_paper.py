"""Forward-only watch for research hypotheses; no alerts, broker connections or real trades."""
import json
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_paper as p
import wave3_research as w
import wave3_asset_profiles as profiles
FREEZE=pd.Timestamp("2026-12-10")
OUT=Path("market_paper")
POLICIES={
    "greek_long_watch":dict(market="Greek Stocks",span=3,entry="wave1",side="LONG",flags=["weekly","ema50_200","macd_turn"],exit="r3_60",r=3.,cost=.003),
    "commodity_long_watch":dict(market="Commodities",span=5,entry="wave1",side="LONG",flags=["weekly","fib_deep"],exit="r2_60",r=2.,cost=.003),
    "greek_profile_watch":dict(market="Greek Stocks",span=3,entry="wave1",side="both",flags=["weekly","ema50_200","macd_turn","gr_liquid_days","gr_cmf"],exit="r3_60",r=3.,cost=.003),
    "commodity_profile_watch":dict(market="Commodities",span=5,entry="wave1",side="LONG",flags=["weekly","fib_deep","cmd_mom120","cmd_channel"],exit="r2_60",r=2.,cost=.003),
}
def watch(f,ticker,name,q):
    d=w.averages(f);week=w.higher(f,"weekly")
    prices=f[["Open","High","Low","Close"]].to_numpy(float)
    c=f.Close.to_numpy();seen=set();rows=[];last_exit=-1
    extra=set(q["flags"]) & set(profiles.MARKETS[q["market"]])
    # These four new profile indicators depend only on this instrument, not market references.
    feat=profiles.feature_frame(f,q["market"],ticker,{}) if extra else None
    for i,st in enumerate(w.structure(f,q["span"])):
        if not st or i<200 or f.index[i]<pd.Timestamp(w.EVAL_START):continue
        z,a,b,sign,ratio,ia,known=st;side="LONG" if sign==1 else "SHORT";atr=d.atr.iloc[i]
        if i-known>15 or sign*(c[i]-b[2])<=0 or not np.isfinite(atr) or atr<=0:continue
        entry=q["entry"]
        if entry=="wave1":passed=sign*(c[i]-a[2])>0
        elif entry=="break3":passed=sign*(c[i]-d["break_high" if sign==1 else "break_low"].iloc[i])>0
        else:raise ValueError("unsupported entry")
        key=(z[1],a[1],b[1])
        if not passed or key in seen:continue
        seen.add(key)
        if f.index[i]<=FREEZE or q["side"] not in ("both",side):continue
        flags={"weekly":week[side].iloc[i],"ema50_200":sign*(d.e50.iloc[i]-d.e200.iloc[i])>0 and sign*d.slope200.iloc[i]>0,
            "macd_turn":sign*(d["hist"].iloc[i]-d["hist"].iloc[i-1])>0,"fib_deep":.5<=ratio<=.786,
            "ema_order":sign*(d.e8.iloc[i]-d.e21.iloc[i])>0 and sign*(d.e21.iloc[i]-d.e50.iloc[i])>0}
        if feat is not None:
            flags.update({k:feat[k+"_"+side].iloc[i] for k in extra})
        if not all(pd.notna(flags[k]) and bool(flags[k]) for k in q["flags"]):continue
        stop=b[2]-sign*.15*atr;row=dict(policy=name,ticker=ticker,market=q["market"],signal_date=f.index[i],direction=side,stop=stop,status="pending_entry")
        if i<=last_exit:row["status"]="skipped_overlap";rows.append(row);continue
        if i+1>=len(f):rows.append(row);continue
        px=prices[i+1,0];risk=sign*(px-stop);target=px+sign*q["r"]*risk
        row.update(entry_date=f.index[i+1],entry_price=px,target=target)
        if risk<=0 or stop<=0 or target<=0 or not .003<=risk/px<=.20:
            row["status"]="cancelled_gap_or_risk";rows.append(row);continue
        _,res=w.outcomes(prices,i,sign,stop);ex=q["exit"];j=res[ex+"_end"]
        if j<0:row["status"]="open";last_exit=len(f)-1
        else:row.update(status="closed",exit_date=f.index[j],net_pct=100*(res[ex]-(q["cost"]-w.COST)));last_exit=j
        rows.append(row)
    return rows
def main():
    end=pd.Timestamp.now(tz="UTC").date().isoformat()
    universe=json.loads(Path("universe/wide_universe.json").read_text())
    rows=[];cover=[]
    for name,q in POLICIES.items():
        for item in universe:
            if item["market"]!=q["market"]:continue
            t=item["ticker"]
            try:
                f=p.download(t,end)
                if len(f)<250:raise ValueError("insufficient data")
                rows.extend(watch(f,t,name,q));cover.append(dict(policy=name,ticker=t,status="ok"))
            except Exception as e:cover.append(dict(policy=name,ticker=t,status="error",error=str(e)))
    OUT.mkdir(exist_ok=True)
    data=pd.DataFrame(rows,columns=["policy","ticker","market","signal_date","direction","stop","status","entry_date","entry_price","target","exit_date","net_pct"])
    data.to_csv(OUT/"signals.csv",index=False);pd.DataFrame(cover).to_csv(OUT/"coverage.csv",index=False)
    report={"freeze":str(FREEZE.date()),"end_exclusive":end,"policies":POLICIES,"results":{}}
    for name in POLICIES:
        a=data[data.policy==name];b=a[a.status=="closed"];cv=[x for x in cover if x["policy"]==name]
        report["results"][name]={"requested":len(cv),"usable":sum(x["status"]=="ok" for x in cv),"counts":{k:int(v) for k,v in a.status.value_counts().items()},"closed":len(b),"wins":int((b.net_pct>0).sum()),"win_pct":round(float(100*(b.net_pct>0).mean()),3) if len(b) else None,"mean_pct":round(float(b.net_pct.mean()),5) if len(b) else None}
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("MARKET_PAPER_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":main()
