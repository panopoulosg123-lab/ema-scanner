"""Five-year historical replay of the current frozen paper configurations."""
import json, math
from pathlib import Path
import numpy as np
import pandas as pd
import champion_macd_addon as a
CFG=json.loads(Path("champion_macd_policy.json").read_text())
START="2021-12-10";END="2026-12-10"
OUT=Path("current_5y")
def metrics(f):
    r=f.ret.to_numpy(float);n=len(r)
    if not n:return dict(n=0,wins=0,losses=0,flat=0,win_pct=None,mean_pct=None,pf=None,payoff=None,mean_r=None,tickers=0)
    z=a.stat(f)
    wins=int((r>0).sum());losses=int((r<0).sum())
    z.update(losses=losses,flat=n-wins-losses,mean_win_pct=100*float(r[r>0].mean()) if wins else None,mean_loss_pct=100*float(r[r<0].mean()) if losses else None,stress_06_win_pct=100*float((r-.003>0).mean()),stress_06_mean_pct=100*float((r-.003).mean()))
    return z

def main():
    f=pd.read_csv("prior/rows.csv.gz",parse_dates=["date","exit_date"])
    assert len(f)>0 and set(CFG["markets"])==set(f.market)
    allrows=[];out={};candidate_counts={}
    for m,p in CFG["markets"].items():
        out[m]={};candidate_counts[m]={}
        for arm,policy,gate in [("original","historical_max","original"),("directional_macd","historical_max","hist_direction"),("market_macd","historical_max",p["gate"]),("risk_original","risk_qualified","original")]:
            if arm=="risk_original" and not p["risk_qualified_rule"]:continue
            g=f[(f.market==m)&(f.policy==policy)]
            candidate_counts[m][arm]=int(((g.date>=START)&(g.date<END)).sum())
            z=a.select(g,gate,START,END).copy();z["arm"]=arm;allrows.append(z)
            out[m][arm]=metrics(z)
    d=pd.concat(allrows,ignore_index=True)
    total={arm:metrics(g) for arm,g in d.groupby("arm")}
    current=d[d.arm=="market_macd"]
    yearly={str(y):metrics(g) for y,g in current.groupby(current.date.dt.year)}
    sides={s:metrics(g) for s,g in current.groupby("direction")}
    market_year={m:{str(y):metrics(g) for y,g in z.groupby(z.date.dt.year)} for m,z in current.groupby("market")}
    # Exact same closed trade on both arms when date, symbol and entry match.
    keys=["market","ticker","date","span","entry","direction"]
    orig=d[d.arm=="original"]; intersection=current.merge(orig[keys],on=keys,how="inner",validate="one_to_one")
    report=dict(start=START,end_exclusive=END,source_run=CFG["audit_run"],source_rows=len(f),markets=out,totals=total,market_year=market_year,yearly=yearly,sides=sides,common_trades=len(intersection),candidate_counts=candidate_counts,selected_rules={m:p["gate"] for m,p in CFG["markets"].items()})
    OUT.mkdir(exist_ok=True)
    d.to_csv(OUT/"closed_trades.csv",index=False)
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False,default=lambda x:x.item()))
    print("CURRENT_5Y_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False,default=lambda x:x.item()),flush=True)
if __name__=="__main__":main()
