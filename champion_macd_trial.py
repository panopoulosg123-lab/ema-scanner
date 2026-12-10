"""Bounded paper-only prospective monitoring. Fixed universe and policy; no orders or messages."""
import argparse,json
from pathlib import Path
import pandas as pd
import numpy as np
import champion_macd_paper as paper

OUT=Path("trial_summary")
START="2026-12-11"
STOP="2027-03-06"  # last scheduled Friday before the source universe artifact expires
ARMS=paper.ARMS

def scan(market,shard,shards):
    # Independent job workspace, so split the unchanged universe without changing repository files.
    path=Path("universe/wide_universe.json")
    u=json.loads(path.read_text())
    items=[x for x in u if x["market"]==market][shard::shards]
    if not items:raise ValueError("empty shard")
    path.write_text(json.dumps(items))
    paper.main(market,0)

def metrics(g):
    z=g[g.status=="closed"].net_pct.dropna().to_numpy(float)
    n=len(z);p=z[z>0];loss=z[z<0]
    return dict(signals=int(len(g)),closed=n,wins=len(p),losses=len(loss),win_pct=round(100*len(p)/n,3) if n else None,
                mean_net_pct=round(float(z.mean()),5) if n else None,
                profit_factor=round(float(p.sum()/-loss.sum()),4) if len(loss) else None,
                open=int((g.status=="open").sum()),pending=int((g.status=="pending_entry").sum()),
                cancelled=int((g.status=="cancelled_gap_or_risk").sum()),overlap=int((g.status=="skipped_overlap").sum()))

def aggregate():
    parts=sorted(Path("parts").glob("trial-part-*"))
    assert len(parts)==15,len(parts)
    cv=pd.concat([pd.read_csv(x/"coverage.csv").assign(market=json.loads((x/"report.json").read_text())["market"]) for x in parts],ignore_index=True)
    data=pd.concat([pd.read_csv(x/"signals.csv") for x in parts],ignore_index=True)
    audit=pd.concat([pd.read_csv(x/"filter_audit.csv") for x in parts],ignore_index=True)
    expected=json.loads(Path("universe/wide_universe.json").read_text())
    assert len(cv)==len(expected) and not cv.duplicated(["market","ticker"]).any(),(len(cv),len(expected))
    assert set(zip(cv.market,cv.ticker))==set((x["market"],x["ticker"]) for x in expected)
    if len(data):assert pd.to_datetime(data.signal_date).min()>pd.Timestamp(START)
    report=dict(mode="paper_only",freeze=START,trial_stop=STOP,requested=len(cv),usable=int((cv.status=="ok").sum()),markets={},totals={})
    for market,p in paper.CONFIG["markets"].items():
        c=cv[cv.market==market];g=data[data.market==market]
        report["markets"][market]=dict(requested=len(c),usable=int((c.status=="ok").sum()),
          arms={arm:metrics(g[g.arm==arm]) for arm in ARMS if arm!="risk_original" or p["risk_qualified_rule"]})
    for arm in ARMS:report["totals"][arm]=metrics(data[data.arm==arm])
    OUT.mkdir(exist_ok=True)
    data.to_csv(OUT/"signals.csv",index=False);audit.to_csv(OUT/"filter_audit.csv",index=False);cv.to_csv(OUT/"coverage.csv",index=False)
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    print("TRIAL_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
    # On a scheduled run, fail visibly if coverage is too low rather than treat missing as no signal.
    if report["usable"]<.8*report["requested"]:raise RuntimeError("coverage below 80%")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["scan","aggregate"]);p.add_argument("--market");p.add_argument("--shard",type=int,default=0);p.add_argument("--shards",type=int,default=1);a=p.parse_args()
    scan(a.market,a.shard,a.shards) if a.mode=="scan" else aggregate()
