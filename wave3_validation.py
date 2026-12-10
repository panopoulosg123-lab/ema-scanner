"""Research validation: fixed historical menu, forward year selection, cluster confidence intervals."""
import ast,json
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_research as w

OUT=Path("wave_validation")
COST=.003
df=pd.read_csv("prior/events.csv.gz",parse_dates=["date",*[k+"_date" for k in w.EXITS]])
for k in w.FLAGS:df[k]=df[k].map(lambda v:str(v).lower() in ("true","1","1.0"))
candidates=pd.read_csv("prior/candidates.csv.gz")
for k in ("train","validation","test"):candidates[k]=candidates[k].map(ast.literal_eval)
old=json.loads(Path("prior/report.json").read_text())
# Frozen candidate menu scored ONLY by 2007-2020. Avoid examining test results for selection.
daily=candidates[~candidates.h4_study].copy()
if daily.empty:raise RuntimeError("no qualified daily candidates")
daily["dev_win"]=[min(a["win_pct"],b["win_pct"]) for a,b in zip(daily.train,daily.validation)]
daily["dev_r"]=[min(a["mean_r"],b["mean_r"]) for a,b in zip(daily.train,daily.validation)]
daily["dev_pf"]=[min(a["pf"],b["pf"]) for a,b in zip(daily.train,daily.validation)]
def qdict(row):return {k:(int(row[k]) if k=="span" else row[k]) for k in ("span","entry","gate","filters","exit")}
def subset(q):
    f=df[(df.span==q["span"])&(df.entry==q["entry"])]
    gate=q["gate"]
    if gate in ("LONG","SHORT"):f=f[f.direction==gate]
    elif gate!="all":
        g=gate.split("/");f=f[f.market==g[0]]
        if len(g)>1:f=f[f.direction==g[1]]
    if q["filters"]!="none":f=f[f[q["filters"].split(" & ")].all(axis=1)]
    ex=q["exit"];f=f.loc[f[ex].notna(),["ticker","market","direction","date","bar","risk_pct",ex,ex+"_end",ex+"_date"]].rename(columns={ex:"pnl",ex+"_end":"endbar",ex+"_date":"exit_date"})
    return f.sort_values(["ticker","bar"])
def period(f,lo,hi):return f[(f.date>=lo)&(f.date<hi)&(f.exit_date<hi)]
def nonoverlap(f):
    keep=[];until={}
    for i,t,b,e in zip(f.index,f.ticker,f.bar,f.endbar):
        if b<=until.get(t,-1):continue
        keep.append(i);until[t]=e
    return f.loc[keep]
def metrics(f,cost=COST):
    r=f.pnl.to_numpy(float)-(cost-w.COST)
    s=w.stat(r,f.risk_pct.to_numpy())
    wins=r[r>0];losses=r[r<0]
    s["payoff"]=round(float(wins.mean()/(-losses.mean())),4) if len(wins) and len(losses) else None
    s["tickers"]=int(f.ticker.nunique())
    return s
def bootstrap(f):
    if len(f)<20:return None
    b=f.assign(win=(f.pnl-(COST-w.COST)>0).astype(int),net=f.pnl-(COST-w.COST),q=f.date.dt.to_period("Q")).groupby("q").agg(n=("win","size"),wins=("win","sum"),ret=("net","sum")).to_numpy()
    if len(b)<4:return None
    rng=np.random.default_rng(42);idx=rng.integers(0,len(b),(2000,len(b)));v=b[idx].sum(1)
    return dict(blocks=len(b),win_ci=[round(float(t),3) for t in np.quantile(100*v[:,1]/v[:,0],[.025,.975])],mean_pct_ci=[round(float(t),5) for t in np.quantile(100*v[:,2]/v[:,0],[.025,.975])])
# Build small diverse candidate menu. One winner by each objective for each gate,
# plus several overall candidates. Never use retrospective test fields.
menu={}
for gate,g in daily.groupby("gate"):
    for sort in (["dev_win","dev_r"],["dev_r","dev_pf"]):
        for _,r in g.sort_values(sort,ascending=False).head(3).iterrows():
            q=qdict(r);menu[json.dumps(q,sort_keys=True)]=q
for sort in (["dev_win","dev_r"],["dev_r","dev_pf"]):
    for _,r in daily.sort_values(sort,ascending=False).head(12).iterrows():
        q=qdict(r);menu[json.dumps(q,sort_keys=True)]=q
# Deduplicate and cache narrowed observations; no overlapping positions per ticker.
items=[]
for q in menu.values():
    f=subset(q)
    a=nonoverlap(period(f,"2007-01-01","2016-01-01"));b=nonoverlap(period(f,"2016-01-01","2021-01-01"))
    ma,mb=metrics(a),metrics(b)
    if ma["n"]<100 or mb["n"]<75 or not w.adequate(ma) or not w.adequate(mb):continue
    items.append((q,f,ma,mb))
print("VALIDATION_MENU",len(menu),"eligible",len(items),flush=True)
def score_win(a,b):return (min(a["win_pct"],b["win_pct"]),min(a["mean_r"],b["mean_r"]))
def score_r(a,b):return (min(a["mean_r"],b["mean_r"]),min(a["win_pct"],b["win_pct"]))
def outcome(q,f,a,b):
    g=nonoverlap(period(f,"2021-01-01",w.END))
    return dict(strategy=q,train=a,validation=b,test=metrics(g),bootstrap=bootstrap(g),stress={str(c):metrics(g,c) for c in (.002,.003,.004,.006)},yearly={str(y):metrics(z) for y,z in g.groupby(g.date.dt.year)})
bestwin=outcome(*max(items,key=lambda x:score_win(x[2],x[3]))) if items else None
bestr=outcome(*max(items,key=lambda x:score_r(x[2],x[3]))) if items else None
# Each year, choose a candidate from the frozen menu solely from the preceding five years,
# using a 3-year train + 2-year validation, and enforce actual closed-trade boundaries.
walk=[]
for objective,score in (("win",score_win),("expectancy",score_r)):
    yearly=[];alltest=[]
    for year in range(2021,2027):
        a,b,c=f"{year-5}-01-01",f"{year-2}-01-01",f"{year}-01-01";end=min(f"{year+1}-01-01",w.END)
        pool=[]
        for q,f,_,_ in items:
            ma=metrics(nonoverlap(period(f,a,b)));mb=metrics(nonoverlap(period(f,b,c)))
            if ma["n"]>=60 and mb["n"]>=40 and w.adequate(ma) and w.adequate(mb):pool.append((q,f,ma,mb))
        if not pool:
            yearly.append(dict(year=year,eligible=0));continue
        q,f,ma,mb=max(pool,key=lambda x:score(x[2],x[3]));g=nonoverlap(period(f,c,end));alltest.append(g)
        yearly.append(dict(year=year,eligible=len(pool),strategy=q,train=ma,validation=mb,test=metrics(g)))
    g=pd.concat(alltest,ignore_index=True) if alltest else pd.DataFrame(columns=["ticker","date","pnl","risk_pct"])
    walk.append(dict(objective=objective,yearly=yearly,combined=metrics(g),bootstrap=bootstrap(g)))
# Fixed independent descriptive comparison per direction and market.
by={}
for gate in sorted({q[0]["gate"] for q in items}):
    subset_items=[x for x in items if x[0]["gate"]==gate]
    by[gate]=outcome(*max(subset_items,key=lambda x:score_win(x[2],x[3])))
report=dict(candidate_menu=len(menu),eligible_after_cost_nonoverlap=len(items),cost=COST,best_win=bestwin,best_expectancy=bestr,walk_forward=walk,by_gate=by)
OUT.mkdir(exist_ok=True)
(OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
print("VALIDATION_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
