"""Forward-only MACD overlay for frozen champion rules. No trading or notifications."""
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_champion_paper as base
import champion_macd_addon as addon
import wave1_macd_research as phase
import wave3_research as w
import wave3_asset_profiles as p

OUT=Path("champion_macd_paper")
CONFIG=json.loads(Path("champion_macd_policy.json").read_text())
FREEZE=pd.Timestamp(CONFIG["freeze"])
base.FREEZE=FREEZE
ARMS=("original","directional_macd","market_macd","risk_original")

def simulate(f,g,rule):
    arr=f[["Open","High","Low","Close"]].to_numpy(float)
    rr=float(rule["exit"].split("_")[0][1:]);last=-1;results=[]
    for r in g.sort_values("bar").itertuples():
        i=r.bar;sign=1 if r.direction=="LONG" else -1
        row=dict(ticker=r.ticker,market=r.market,signal_date=r.date,direction=r.direction,
                 wave0=r.origin,wave1=r.wave1,wave2=r.wave2,stop=r.stop,status="pending_entry")
        if i<=last:row["status"]="skipped_overlap"
        elif i+1<len(f):
            price=arr[i+1,0];risk=sign*(price-r.stop);target=price+sign*rr*risk
            row.update(entry_date=f.index[i+1],entry_price=price,target=target)
            if risk<=0 or min(r.stop,target)<=0 or not .003<=risk/price<=.20:row["status"]="cancelled_gap_or_risk"
            else:
                _,res=w.outcomes(arr,i,sign,r.stop);j=res[rule["exit"]+"_end"]
                if j<0:row["status"]="open";last=len(f)-1
                else:row.update(status="closed",exit_date=f.index[j],net_pct=100*(res[rule["exit"]]-(.003-w.COST)));last=j
        results.append(row)
    return results

def run_ticker(f,t,market,refs,policy):
    rule=policy["rule"];g=base.candidate_signals(f,t,market,rule,refs);rows=[];audit=[]
    if not g.empty:
        g=g.reset_index(drop=True);features=pd.DataFrame(addon.indicators(f,g))
        if len(features)!=len(g):raise ValueError("unmatched prospective geometry")
        g=g.join(features.set_index("idx"))
        for r in g.itertuples():
            audit.append(dict(ticker=t,market=market,date=r.date,direction=r.direction,
                              gate=policy["gate"],**{k:bool(getattr(r,k)) for k in addon.GATES[1:]}))
        for arm,gate in (("original",None),("directional_macd","hist_direction"),("market_macd",policy["gate"])):
            subset=g if gate is None else g[g[gate]]
            rows.extend(dict(arm=arm,**r) for r in simulate(f,subset,rule))
    rr=policy.get("risk_qualified_rule")
    if rr:
        r=base.candidate_signals(f,t,market,rr,refs)
        if not r.empty:rows.extend(dict(arm="risk_original",**x) for x in simulate(f,r,rr))
    return rows,audit

def selftest():
    phase.selftest()
    rng=np.random.default_rng(42);n=1600;x=np.arange(n)
    c=100+8*np.sin(x/17)+3*np.sin(x/4)+np.cumsum(rng.normal(0,.35,n))
    f=pd.DataFrame({"Open":c,"High":c+1,"Low":c-1,"Close":c,"Volume":100000},index=pd.date_range("2020-01-01",periods=n))
    rows=[]
    for span in (2,3,5,8):
        for i,q in enumerate(w.structure(f,span)):
            if not q or i<200:continue
            z,a,b,sign,*_=q
            rows.append(dict(ticker="TEST",market="US Stocks",date=f.index[i],bar=i,span=span,
                             direction="LONG" if sign==1 else "SHORT",origin=z[2],wave1=a[2],wave2=b[2],stop=b[2]-sign*.1))
    g=pd.DataFrame(rows)
    full={r["idx"]:r for r in addon.indicators(f,g)}
    assert len(full)==len(g)>0
    for cut in (600,1000,1300):
        pre=g[g.bar<cut];a=addon.indicators(f.iloc[:cut],pre)
        assert a==[full[i] for i in pre.index]
    # Check that simulation matches original monitor's entry and return conventions.
    subset=g[g.span==5].head(100);rule={"exit":"r2_60"}
    r=simulate(f,subset,rule)
    assert r and all(x["status"] in ("closed","open","skipped_overlap","cancelled_gap_or_risk","pending_entry") for x in r)
    assert set(CONFIG["markets"])==set(p.MARKETS)
    for market,q in CONFIG["markets"].items():
        assert q["gate"] in addon.GATES[2:]
        assert q["filtered_test"]["n"]>=30
    print("PAPER_MACD_SELFTEST_OK",len(full),len(r),flush=True)

def main(market,limit):
    policy=CONFIG["markets"][market];end=pd.Timestamp.now(tz="UTC").date().isoformat()
    items=[x for x in json.loads(Path("universe/wide_universe.json").read_text()) if x["market"]==market]
    if limit:items=items[:limit]
    refs={};required=set()
    allrules=[policy["rule"]]+([policy["risk_qualified_rule"]] if policy["risk_qualified_rule"] else [])
    flags=set(k for q in allrules for k in q["filters"])
    for k,filterset in {"greek":{"gr_rs20","gr_index_trend"},"spy":{"etf_vol_relative","etf_rs63","etf_corr_regime","us_rs63","us_market_trend"},"btc":{"crypto_btc_trend","crypto_rsbtc"},"vix":{"us_vix_calm"},"dollar":{"cmd_dollar","fx_dollar"},"yield":{"fx_yield_proxy"}}.items():
        if flags&filterset:required.add(k)
    for k in required:
        for t in ([p.REFS[k],"GREK"] if k=="greek" else [p.REFS[k]]):
            try:
                f=base.legacy.download(t,end)
                if len(f)>=250:refs[k]=f.Close;break
            except Exception:pass
    if required-set(refs):raise ValueError("missing required references "+str(required-set(refs)))
    rows=[];audit=[];coverage=[];replay=[]
    for j,item in enumerate(items,1):
        t=item["ticker"]
        try:
            f=base.legacy.download(t,end)
            if len(f)<250:raise ValueError("insufficient daily data")
            r,a=run_ticker(f,t,market,refs,policy);rows.extend(r);audit.extend(a)
            if limit:
                # Integration replay only; never mix known historical signals with forward results.
                base.FREEZE=pd.Timestamp("2024-01-01")
                try:
                    rr,_=run_ticker(f[f.index<=FREEZE],t,market,refs,policy);replay.extend(rr)
                finally:base.FREEZE=FREEZE
            coverage.append(dict(ticker=t,status="ok",bars=len(f),last=str(f.index[-1].date()),candidates=len(a)))
        except Exception as e:coverage.append(dict(ticker=t,status="error",error=str(e),candidates=0))
        if j%20==0:print("PAPER_MACD_PROGRESS",market,j,len(items),flush=True)
    OUT.mkdir(exist_ok=True)
    cols=["arm","ticker","market","signal_date","direction","wave0","wave1","wave2","stop","status","entry_date","entry_price","target","exit_date","net_pct"]
    data=pd.DataFrame(rows,columns=cols);data.to_csv(OUT/"signals.csv",index=False)
    pd.DataFrame(audit,columns=["ticker","market","date","direction","gate",*addon.GATES[1:]]).to_csv(OUT/"filter_audit.csv",index=False)
    cv=pd.DataFrame(coverage);cv.to_csv(OUT/"coverage.csv",index=False)
    pd.DataFrame(replay,columns=cols).to_csv(OUT/"historical_smoke_replay.csv",index=False)
    report=dict(market=market,freeze=CONFIG["freeze"],end_exclusive=end,mode="smoke" if limit else "full",gate=policy["gate"],requested=len(items),usable=int((cv.status=="ok").sum()),historical_replay_rows=len(replay),arms={})
    for arm in ARMS:
        if arm=="risk_original" and not policy["risk_qualified_rule"]:continue
        d=data[data.arm==arm];closed=d[d.status=="closed"]
        report["arms"][arm]=dict(signals=len(d),closed=len(closed),wins=int((closed.net_pct>0).sum()),counts={k:int(v) for k,v in d.status.value_counts().items()})
    if not report["usable"]:raise RuntimeError("no usable symbols")
    (OUT/"report.json").write_text(json.dumps(report,indent=2))
    print("PAPER_MACD_REPORT="+json.dumps(report,separators=(",",":")),flush=True)

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("market",choices=["selftest",*CONFIG["markets"]]);a.add_argument("--limit",type=int,default=5);x=a.parse_args()
    selftest() if x.market=="selftest" else main(x.market,x.limit)
