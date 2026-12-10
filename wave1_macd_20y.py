"""Fixed-parameter 20-year extension of the isolated five-year MACD experiment."""
import argparse,json
from pathlib import Path
import pandas as pd
import wave1_macd_research as m

m.START="2006-12-10"
m.END="2026-12-10"
m.SPLITS=[(m.START,"2016-12-10"),("2016-12-10",m.END)]
m.OUT=Path("macd20_results")

def scan(shard,shards):
    u=json.loads(Path("universe/wide_universe.json").read_text())
    rows=[];cov=[];items=u[shard::shards]
    for j,item in enumerate(items,1):
        t=item["ticker"];market=item["market"]
        try:
            f=m.w.download(t)
            if len(f)<250:raise ValueError("insufficient daily data")
            es=m.events(f,t,market);rows.extend(es)
            cov.append(dict(ticker=t,market=market,status="ok",bars=len(f),
                            first=str(f.index[0].date()),last=str(f.index[-1].date()),events=len(es)))
        except Exception as e:cov.append(dict(ticker=t,market=market,status="error",error=str(e),events=0))
        if j%10==0 or j==len(items):print("MACD20_PROGRESS",shard,j,len(items),len(rows),flush=True)
    m.OUT.mkdir(exist_ok=True)
    pd.DataFrame(rows).to_csv(m.OUT/"events.csv.gz",index=False,compression="gzip")
    pd.DataFrame(cov).to_csv(m.OUT/"coverage.csv",index=False)

def aggregate(shards):
    m.aggregate(shards)
    cov=pd.read_csv(m.OUT/"coverage.csv")
    f=cov[cov.status=="ok"].copy()
    f["starts_before"]=f["first"]<=m.START
    f["near_end"]=f["last"]>="2026-12-02"
    f["full_window"]=f.starts_before&f.near_end
    coverage={market:dict(usable=len(g),starts_before=int(g.starts_before.sum()),
                           full_window=int(g.full_window.sum()),first=g["first"].min(),last=g["last"].max())
              for market,g in f.groupby("market")}
    df=pd.read_csv(m.OUT/"metrics.csv")
    side=df[(df.market=="ALL")&(df.period=="all")&(df.side!="ALL")]
    sides={v:{r.side:[int(r.n),int(r.wins),r.win_pct,r.mean_pct,r.pf] for r in g.itertuples()} for v,g in side.groupby("variant")}
    # Identical comparison restricted to instruments present at the beginning
    # and end of the sample, an additional (survivorship-conditioned) sensitivity.
    ev=pd.read_csv(m.OUT/"events.csv.gz")
    ev=ev[ev.ticker.isin(f.loc[f.full_window,"ticker"])]
    full={}
    for v in m.VARIANTS:
        g=m.nonoverlap(m.select(ev,v))
        full[v]=m.stat(g)
    supplemental=dict(coverage=coverage,sides=sides,full_window_sensitivity=full)
    (m.OUT/"coverage_detail.json").write_text(json.dumps(supplemental,indent=2,allow_nan=False))
    print("MACD20_DETAIL="+json.dumps(supplemental,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["scan","aggregate","selftest"]);p.add_argument("--shard",type=int,default=0);p.add_argument("--shards",type=int,default=16);a=p.parse_args()
    if a.mode=="selftest":m.selftest()
    elif a.mode=="scan":scan(a.shard,a.shards)
    else:aggregate(a.shards)
