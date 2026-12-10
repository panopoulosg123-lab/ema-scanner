"""Research-only FX cost sensitivity on frozen observations. No broker execution."""
import json
from pathlib import Path
import pandas as pd
import wave3_market_research as m
import wave3_research as w
import wave3_subwaves as sub
COSTS=(.0005,.001,.002,.003)
f=pd.read_csv("prior/events.csv.gz",parse_dates=["date",*[k+"_date" for k in w.EXITS]])
for k in (*w.FLAGS,*sub.NEW,*m.NEW):f[k]=f[k].map(lambda v:str(v).lower() in ("true","1","1.0"))
dev=f[f.date<m.PERIODS[1][1]]
best={c:None for c in COSTS};counts={c:0 for c in COSTS};tested=0
def rank(a,b):return (min(a["win_pct"],b["win_pct"]),min(a["n"],b["n"]),min(a["payoff"],b["payoff"]))
for (span,entry),g in dev.groupby(["span","entry"]):
    for side in ("both","LONG","SHORT"):
        h=g if side=="both" else g[g.direction==side]
        for flags in m.menu("Forex"):
            j=h[h[list(flags)].all(axis=1)] if flags else h
            if len(j)<80:continue
            for ex in w.EXITS:
                q=(int(span),entry,side,flags,ex)
                if any(((j.date>=lo)&(j.date<hi)&j[ex].notna()&(j[ex+"_date"]<hi)).sum()<n for (lo,hi),n in zip(m.PERIODS[:2],(50,30))):continue
                a,b=[m.subset(j,q,*p) for p in m.PERIODS[:2]];tested+=1
                for cost in COSTS:
                    aa,bb=m.stats(a,cost),m.stats(b,cost)
                    if not m.qualifies(aa,bb):continue
                    counts[cost]+=1
                    score=rank(aa,bb)
                    if best[cost] is None or score>best[cost][0]:best[cost]=(score,q,aa,bb)
    print("FX_COST_PROGRESS",span,entry,tested,counts,flush=True)
results={}
for cost in COSTS:
    item=best[cost]
    r={"qualified":counts[cost],"selected":None}
    if item:
        _,q,a,b=item
        g=m.subset(f,q,*m.PERIODS[2])
        r["selected"]={"rule":dict(zip(("span","entry","side","filters","exit"),q)),"train":a,"validation":b,"test":m.stats(g,cost),"stress":{str(c):m.stats(g,c) for c in COSTS},"yearly":{str(y):m.stats(z,cost) for y,z in g.groupby(g.date.dt.year)}}
    results[str(cost)]=r
out={"tested":tested,"scenarios":results,"note":"hypothetical round-trip costs, not observed broker fills or financing"}
Path("fx_cost_results").mkdir(exist_ok=True)
Path("fx_cost_results/report.json").write_text(json.dumps(out,indent=2,allow_nan=False))
print("FX_COST_REPORT="+json.dumps(out,separators=(",",":"),allow_nan=False),flush=True)
