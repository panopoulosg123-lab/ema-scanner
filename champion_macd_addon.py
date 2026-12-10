"""Frozen historical champions + classical MACD only; no production changes."""
import argparse,json,bisect
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_research as w
import wave3_asset_profiles as p
import wave3_subwaves as sub
import wave1_macd_research as m

OUT=Path("champion_macd")
KEY=["ticker","date","span","entry"]
GATES=("original","matched_original","hist_direction","cross5","phase_wave2","phase_wave12","phase_reversal","phase_wave2_hist")
CONFIG=json.loads(Path("champion_policies.json").read_text()) if Path("champion_policies.json").exists() else {}
def true(s):return s.map(lambda v:str(v).lower() in ("true","1","1.0"))
def candidates():
    b=pd.read_csv("sub/events.csv.gz",usecols=KEY+["market","origin","wave1","wave2","quality",*sub.NEW],parse_dates=["date"])
    frames=[]
    for market,pol in CONFIG["markets"].items():
        path=Path("profile")/(market.replace(" ","_")+".csv.gz")
        if not path.exists():continue
        a=pd.read_csv(path,parse_dates=["date",*[k+"_date" for k in w.EXITS]])
        a=a.merge(b[b.market==market].drop(columns="market"),on=KEY,how="inner",validate="one_to_one")
        for name in ("historical_max","risk_qualified"):
            if not pol.get(name):continue
            rule=pol[name]["rule"];ex=rule["exit"]
            g=a[(a.span==rule["span"])&(a.entry==rule["entry"])].copy()
            if rule["side"]!="both":g=g[g.direction==rule["side"]]
            for k in rule["filters"]:
                g=g[g.quality>=int(k.split("_")[1])] if k.startswith("score_") else g[true(g[k])]
            g=g[KEY+["market","direction","bar","origin","wave1","wave2","risk_pct",ex,ex+"_end",ex+"_date"]].rename(columns={ex:"ret",ex+"_end":"endbar",ex+"_date":"exit_date"})
            g["ret"]-=.001;g["policy"]=name
            frames.append(g)
    return pd.concat(frames,ignore_index=True) if frames else pd.DataFrame()

def indicators(f,g):
    f=f.copy()
    if f.index.tz is not None:f.index=f.index.tz_localize(None)
    a=w.averages(f);hist=a["hist"].to_numpy();atr=a.atr.to_numpy();c=f.Close.to_numpy()
    points=m.macd_pivots(f);times=list(points);swings=list(points.values())
    loc={v:i for i,v in enumerate(f.index)}
    snap={int(s):list(w.structure(f,int(s))) for s in g.span.unique()}
    rows=[]
    def match(a,b):
        return a[0]==b[0] and abs(a[1]-b[1])<=3 and abs(a[2]-b[2])<=.5*atr[b[1]]
    for r in g.itertuples():
        i=loc.get(r.date,-1);q=snap[r.span][i] if i>=0 else None
        if not q:continue
        z,x,b,sign,*_=q
        if sign!=(1 if r.direction=="LONG" else -1) or not np.allclose([z[2],x[2],b[2]],[r.origin,r.wave1,r.wave2],rtol=.0002,atol=.00001):continue
        n=bisect.bisect_right(times,i);past=swings[:n]
        # Only completed phases known at signal time.
        phase2=bool(past and match(past[-1],b))
        phase12=bool(n>=3 and all(match(j,k) for j,k in zip(past[-3:],(z,x,b))))
        rev=False
        for j in range(n-1,2,-1):
            if past[j][1]<z[1]-3:break
            if match(past[j],z) and m.reversal_setup(past[:j+1],sign):
                level=past[j-1][2]
                rev=bool(np.any(sign*(c[z[1]+1:x[1]+1]-level)>0));break
        recent=any(sign*hist[j]>0 and sign*hist[j-1]<=0 for j in range(max(1,i-4),i+1))
        direction=bool(sign*hist[i]>0)
        rows.append(dict(idx=r.Index,matched_original=True,hist_direction=direction,cross5=recent,
                         phase_wave2=phase2,phase_wave12=phase12,phase_reversal=rev,
                         phase_wave2_hist=phase2 and direction))
    return rows

def scan():
    f=candidates()
    for k in GATES[1:]:f[k]=False
    errors=[]
    for i,(ticker,g) in enumerate(f.groupby("ticker"),1):
        try:
            a=w.download(ticker)
            z=pd.DataFrame(indicators(a,g))
            if not z.empty:
                z=z.set_index("idx")
                f.loc[z.index,list(GATES[1:])]=z[list(GATES[1:])]
            errors.append(dict(ticker=ticker,requested=len(g),matched=len(z)))
        except Exception as e:errors.append(dict(ticker=ticker,requested=len(g),matched=0,error=str(e)))
        if i%20==0:print("CHAMPION_MACD_PROGRESS",i,flush=True)
    OUT.mkdir(exist_ok=True)
    f.to_csv(OUT/"rows.csv.gz",index=False,compression="gzip")
    pd.DataFrame(errors).to_csv(OUT/"coverage.csv",index=False)

def select(g,gate,lo,hi):
    g=g[(g.date>=lo)&(g.date<hi)]
    if gate!="original":g=g[true(g[gate])]
    g=g.sort_values(["ticker","bar"])
    until={};idx=[]
    for r in g.itertuples():
        if r.bar<=until.get(r.ticker,-1):continue
        until[r.ticker]=r.endbar if r.endbar>=0 else 10**12
        if pd.notna(r.ret) and pd.notna(r.exit_date) and r.exit_date<pd.Timestamp(hi):idx.append(r.Index)
    return g.loc[idx]
def stat(g):
    a=g.ret.to_numpy(float);s=w.stat(a,g.risk_pct)
    pos=a[a>0];neg=a[a<0]
    s.update(tickers=int(g.ticker.nunique()),payoff=round(float(pos.mean()/-neg.mean()),4) if len(pos) and len(neg) else None)
    return s
def aggregate():
    parts=sorted(Path("parts").glob("champion-macd-*"))
    assert len(parts)==16,len(parts)
    f=pd.concat([pd.read_csv(x/"rows.csv.gz",parse_dates=["date","exit_date"]) for x in parts],ignore_index=True)
    cov=pd.concat([pd.read_csv(x/"coverage.csv") for x in parts],ignore_index=True)
    report=dict(candidates=len(f),matched=int(true(f.matched_original).sum()),markets={})
    records=[]
    for market,pol in CONFIG["markets"].items():
        periods=p.CRYPTO_PERIODS if market=="Crypto" else p.PERIODS
        report["markets"][market]={}
        for name in ("historical_max","risk_qualified"):
            if not pol.get(name):continue
            g=f[(f.market==market)&(f.policy==name)]
            out={}
            for gate in GATES:
                stats={}
                for part,(lo,hi) in zip(("train","validation","test"),periods):
                    s=stat(select(g,gate,lo,hi));stats[part]=s
                    records.append(dict(market=market,policy=name,gate=gate,period=part,**s))
                out[gate]=stats
            ref=pol[name]
            same=all(out["original"][k]["n"]==ref[k]["n"] and out["original"][k]["wins"]==ref[k]["wins"] for k in ("train","validation","test"))
            report["markets"][market][name]=dict(baseline_exact=same,rule=ref["rule"],gates=out)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(records).to_csv(OUT/"metrics.csv",index=False)
    cov.to_csv(OUT/"coverage.csv",index=False)
    f.to_csv(OUT/"rows.csv.gz",index=False,compression="gzip")
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False,default=lambda x:x.item()))
    compact={market:{name:dict(exact=r["baseline_exact"],gates={k:{p:[s["n"],s["wins"],s["win_pct"],s["mean_pct"],s["pf"],s["payoff"]] for p,s in a.items()} for k,a in r["gates"].items()}) for name,r in v.items()} for market,v in report["markets"].items()}
    print("CHAMPION_MACD_REPORT="+json.dumps(dict(candidates=report["candidates"],matched=report["matched"],markets=compact),separators=(",",":"),allow_nan=False,default=lambda x:x.item()),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("mode",choices=["scan","aggregate"]);x=a.parse_args();scan() if x.mode=="scan" else aggregate()
