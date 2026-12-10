"""Frozen forward-only paper monitor. No broker, no Telegram, no order execution."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf
import wave3_research as w

FREEZE=pd.Timestamp("2026-12-10")
COST=.003
OUT=Path("paper_results")
STRATEGIES={
    "greek":{"market":"Greek Stocks","span":3,"direction":None,"filters":["weekly","ema50_200","macd_turn"],"exit":"r3_60","target_r":3.0},
    "us":{"market":"US Stocks","span":8,"direction":"LONG","filters":["ema50_200","convergence"],"exit":"r1.5_60","target_r":1.5}
}
COLS=["strategy","ticker","market","signal_date","direction","wave0","wave1","wave2","stop","status","entry_date","entry_price","risk_pct","target","exit_date","net_pct"]
def download(ticker,end):
    f=yf.download(ticker,start=w.START,end=end,interval="1d",auto_adjust=True,progress=False,threads=False,timeout=25)
    if isinstance(f.columns,pd.MultiIndex):f.columns=f.columns.get_level_values(0)
    if f.empty:return f
    f=f.dropna(subset=["Open","High","Low","Close"]).sort_index()
    f=f[~f.index.duplicated(keep="last")]
    if f.index.tz is not None:f=f.copy();f.index=f.index.tz_localize(None)
    p=f[["Open","High","Low","Close"]]
    return f.loc[np.isfinite(p).all(axis=1)&(p>0).all(axis=1)&(f.High>=f.Low)]
def monitor(f,ticker,scope):
    q=STRATEGIES[scope];d=w.averages(f);week=w.higher(f,"weekly")
    c=f.Close.to_numpy();a=f[["Open","High","Low","Close"]].to_numpy(float)
    seen=set();rows=[];last_exit=-1
    for i,st in enumerate(w.structure(f,q["span"])):
        if not st or i<200 or f.index[i]<pd.Timestamp(w.EVAL_START):continue
        z,p1,p2,sign,ratio,ia,known=st;side="LONG" if sign==1 else "SHORT"
        atr=d.atr.iloc[i]
        if i-known>15 or sign*(c[i]-p2[2])<=0 or not np.isfinite(atr) or atr<=0 or sign*(c[i]-p1[2])<=0:continue
        key=(z[1],p1[1],p2[1])
        if key in seen:continue
        seen.add(key) # identical first-break rule, including pre-freeze history
        if f.index[i]<=FREEZE or q["direction"] not in (None,side):continue
        flags={"weekly":week[side].iloc[i],"ema50_200":sign*(d.e50.iloc[i]-d.e200.iloc[i])>0 and sign*d.slope200.iloc[i]>0,
            "macd_turn":sign*(d["hist"].iloc[i]-d["hist"].iloc[i-1])>0,"convergence":bool(d.convergence.iloc[i])}
        if not all(pd.notna(flags[k]) and bool(flags[k]) for k in q["filters"]):continue
        stop=p2[2]-sign*.15*atr
        row=dict(strategy=scope,ticker=ticker,market=q["market"],signal_date=f.index[i],direction=side,wave0=z[2],wave1=p1[2],wave2=p2[2],stop=stop,status="pending_entry")
        if i<=last_exit:
            row["status"]="skipped_overlap";rows.append(row);continue
        if i+1>=len(f):
            rows.append(row);continue
        entry=a[i+1,0];risk=sign*(entry-stop);target=entry+sign*q["target_r"]*risk
        row.update(entry_date=f.index[i+1],entry_price=entry,risk_pct=risk/entry,target=target)
        if risk<=0 or stop<=0 or target<=0 or not .003<=risk/entry<=.20:
            row["status"]="cancelled_gap_or_risk";rows.append(row);continue
        risk,res=w.outcomes(a,i,sign,stop);ex=q["exit"];j=res[ex+"_end"]
        if j<0:row["status"]="open";last_exit=len(f)-1
        else:row.update(status="closed",exit_date=f.index[j],net_pct=100*(res[ex]-(COST-w.COST)));last_exit=j
        rows.append(row)
    return rows

def main(scope):
    end=pd.Timestamp.now(tz="UTC").date().isoformat()
    # Current UTC date is excluded so unfinished daily candles never enter the calculations.
    items=json.loads(Path("universe/wide_universe.json").read_text())
    rows=[];coverage=[]
    scopes=list(STRATEGIES) if scope=="all" else [scope]
    for name in scopes:
        q=STRATEGIES[name]
        for item in items:
            if item["market"]!=q["market"]:continue
            t=item["ticker"]
            try:
                f=download(t,end)
                if len(f)<250:raise ValueError("insufficient data")
                rows.extend(monitor(f,t,name));coverage.append({"strategy":name,"ticker":t,"status":"ok","last":str(f.index[-1].date())})
            except Exception as e:coverage.append({"strategy":name,"ticker":t,"status":"error","error":str(e)})
    OUT.mkdir(exist_ok=True)
    data=pd.DataFrame(rows,columns=COLS);data.to_csv(OUT/"paper_signals.csv",index=False);pd.DataFrame(coverage).to_csv(OUT/"coverage.csv",index=False)
    closed=data[data.status=="closed"]
    report=dict(freeze=str(FREEZE.date()),data_end_exclusive=end,scope=scope,strategies=STRATEGIES,requested=len(coverage),usable=sum(x["status"]=="ok" for x in coverage),status_counts={str(k):int(v) for k,v in data.status.value_counts().items()},
        closed=len(closed),wins=int((closed.net_pct>0).sum()),win_pct=round(float(100*(closed.net_pct>0).mean()),3) if len(closed) else None,mean_pct=round(float(closed.net_pct.mean()),5) if len(closed) else None)
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("PAPER_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--scope",choices=["greek","us","all"],default="greek");main(p.parse_args().scope)
