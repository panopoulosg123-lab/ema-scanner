"""Pool all asset classes using fixed policies, no new optimization."""
from pathlib import Path
import pandas as pd,numpy as np,json
import wave3_research as w
parts=sorted(Path("sub_parts").glob("subwave-shard-*"))
assert len(parts)==16
cols=["ticker","date","span","entry","market","direction","bar","risk_pct","monthly","weekly","ema_order","fib_deep","five","fib_tight","abc_zigzag","ema_cross","quality","r1.5_20","r1.5_20_end","r1.5_20_date","r3_60","r3_60_end","r3_60_date"]
df=pd.concat([pd.read_csv(x/"events.csv.gz",usecols=cols,parse_dates=["date","r1.5_20_date","r3_60_date"]) for x in parts],ignore_index=True)
for k in ["monthly","weekly","ema_order","fib_deep","five","fib_tight","abc_zigzag","ema_cross"]:df[k]=df[k].map(lambda v:str(v).lower() in ("true","1","1.0"))
df=df[(df.date>="2021-01-01")&(df.date<w.END)&(df.span==8)&(df.entry=="wave1")]
def evaluate(mask,ex):
    f=df[mask&df[ex].notna()&(df[ex+"_date"]<w.END)].sort_values(["ticker","bar"])
    until={};idx=[]
    for i,t,b,e in zip(f.index,f.ticker,f.bar,f[ex+"_end"]):
        if b<=until.get(t,-1):continue
        idx.append(i);until[t]=e
    f=f.loc[idx]
    def metrics(x):
        a=w.stat(x[ex].to_numpy(float)-(.003-w.COST),x.risk_pct.to_numpy(float));a["symbols"]=int(x.ticker.nunique());return a
    return dict(pooled=metrics(f),markets={str(k):metrics(x) for k,x in f.groupby("market")},directions={str(k):metrics(x) for k,x in f.groupby("direction")})
report={
 "period":["2021-01-01",w.END],"cost":.003,
 "previous_common":evaluate(df[["monthly","weekly","ema_order","fib_deep"]].all(axis=1),"r1.5_20"),
 "new_common":evaluate(df[["five","fib_tight","weekly"]].all(axis=1),"r3_60"),
 "new_abc_long_only":evaluate(df[["abc_zigzag","ema_cross"]].all(axis=1)&(df.direction=="LONG"),"r1.5_20"),
 "score85_common":evaluate(df.quality>=85,"r1.5_20")}
Path("pooled_results").mkdir(exist_ok=True)
Path("pooled_results/report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
print("POOLED_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
