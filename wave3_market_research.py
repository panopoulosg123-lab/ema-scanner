"""Research only: market-specific Elliott rules, causal filters, frozen historical evaluation."""
import argparse, itertools, json
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_research as w
import wave3_subwaves as sub

OUT=Path("market_research")
MARKETS=("Greek Stocks","Forex","Commodities")
BASE=.003
PERIODS=(("2007-01-01","2016-01-01"),("2016-01-01","2021-01-01"),("2021-01-01",w.END))
NEW=("adx20","adx25_dir","adx_rising","vol_normal","vol_trend","quiet_gap","liquid","index_weekly","seasonal","room","risk_normal","rsi_direction")
GROUPS={"GC=F":"metals","SI=F":"metals","HG=F":"metals","PL=F":"metals","PA=F":"metals","CL=F":"energy","BZ=F":"energy","NG=F":"energy","LE=F":"livestock","HE=F":"livestock"}
BASELINE=(8,"wave1","both",("monthly","weekly","ema_order","fib_deep"),"r1.5_20")
GREEK=(3,"wave1","both",("weekly","ema50_200","macd_turn"),"r3_60")
def group(t,m):
    if m=="Commodities":return GROUPS.get(t,"agriculture")
    if m=="Forex":return "USD pairs" if "USD" in t else "crosses"
    return "Athens"

def enrich(f,rows,market,bench=None):
    if f.index.tz is not None:f=f.copy();f.index=f.index.tz_localize(None)
    a=w.averages(f);c=f.Close;h=f.High;l=f.Low;atr=a.atr
    up=h.diff();down=-l.diff()
    p=up.where((up>down)&(up>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    m=down.where((down>up)&(down>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    adx=(100*(p-m).abs()/(p+m).replace(0,np.nan)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    natr=atr/c
    lo=natr.shift().rolling(252,min_periods=126).quantile(.2)
    hi=natr.shift().rolling(252,min_periods=126).quantile(.8)
    gap=(f.Open-c.shift()).abs()/atr.shift()
    turnover=(f.Volume*c).shift().rolling(20,min_periods=15).median() if "Volume" in f else pd.Series(np.nan,index=f.index)
    change=c.diff();gain=change.clip(lower=0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    loss=(-change.clip(upper=0)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    rsi=100*gain/(gain+loss).replace(0,np.nan)
    # Month-of-year direction derived ONLY from completed months in previous calendar years.
    monthly=c.resample("ME").last().pct_change(fill_method=None)
    season={}
    for year in sorted(set(f.index.year)):
        hist=monthly[(monthly.index.year<year)&(monthly.index.year>=year-8)]
        for mo in range(1,13):
            z=hist[hist.index.month==mo].dropna()
            season[(year,mo)]=float((z>0).mean()) if len(z)>=4 else np.nan
    s=pd.Series([season[(d.year,d.month)] for d in f.index],index=f.index)
    d=pd.DataFrame({"adx20":adx>=20,"adx_rising":(adx>=20)&(adx>adx.shift(5)),
        "vol_normal":(natr>=lo)&(natr<=hi),"vol_trend":(natr>=natr.shift().rolling(60,min_periods=40).median())&(natr<=hi),
        "quiet_gap":gap.rolling(5,min_periods=5).max()<=1,
        "liquid":turnover>=100000,"adx25_long":(adx>=25)&(p>m),"adx25_short":(adx>=25)&(m>p),
        "season_long":s>=.625,"season_short":s<=.375,"rsi_long":rsi.between(50,72),"rsi_short":rsi.between(28,50),
        "atr":atr,"close":c},index=f.index)
    z=pd.DataFrame(rows)
    if z.empty:return z
    x=d.reindex(pd.DatetimeIndex(z.date)).reset_index(drop=True)
    long=z.direction=="LONG"
    for k in ("adx20","adx_rising","vol_normal","vol_trend","quiet_gap","liquid"):z[k]=x[k].fillna(False)
    for k,a1,a2 in (("adx25_dir","adx25_long","adx25_short"),("seasonal","season_long","season_short"),("rsi_direction","rsi_long","rsi_short")):
        z[k]=np.where(long,x[a1].fillna(False),x[a2].fillna(False))
    z["room"]=(np.where(long,1,-1)*(x.close-z.wave2)<=2.5*x.atr)
    z["risk_normal"]=(np.where(long,1,-1)*(x.close-z.wave2)+.15*x.atr)<=3*x.atr
    z["index_weekly"]=False
    if bench is not None:
        bw=w.higher(bench,"weekly")
        y=bw.reindex(pd.DatetimeIndex(z.date),method="ffill").reset_index(drop=True)
        z["index_weekly"]=np.where(long,y.LONG.fillna(False),y.SHORT.fillna(False))
    z["subgroup"]=[group(t,market) for t in z.ticker]
    return z

def scan(market):
    items=[x for x in json.loads(Path("universe/wide_universe.json").read_text()) if x["market"]==market]
    rows=[];coverage=[];bench=None
    if market=="Greek Stocks":
        for t in ("^ATG","GREK"):
            try:
                b=w.download(t)
                if len(b)>=250:
                    if b.index.tz is not None:b.index=b.index.tz_localize(None)
                    bench=b;print("BENCH",t,flush=True);break
            except Exception as e:print("BENCH_ERROR",t,str(e),flush=True)
    for item in items:
        t=item["ticker"]
        try:
            f=w.download(t)
            if len(f)<250:raise ValueError("insufficient data")
            h=None
            try:h=w.h4(w.download(t,"1h"))
            except Exception as e:print("H4_ERROR",t,str(e)[:120],flush=True)
            z=enrich(f,w.events(f,t,market,None,h),market,bench)
            if len(z):
                nested=sub.nested(f,z)
                z=z.merge(nested,on=["ticker","date","span","entry"],how="left",validate="one_to_one")
                rows.append(z)
            coverage.append(dict(ticker=t,market=market,status="ok",bars=len(f),first=str(f.index[0]),last=str(f.index[-1]),events=len(z)))
        except Exception as e:coverage.append(dict(ticker=t,market=market,status="error",error=str(e),events=0))
        print("MARKET_SCAN",t,coverage[-1],flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(coverage).to_csv(OUT/"coverage.csv",index=False)
    if not rows:raise RuntimeError("no events for "+market)
    pd.concat(rows,ignore_index=True).to_csv(OUT/"events.csv.gz",index=False,compression="gzip")

def menu(market):
    common=[(),("weekly",),("ema_order",),("ema50_200",),("macd_turn",),("monthly","weekly"),
      ("weekly","ema50_200"),("weekly","ema50_200","macd_turn"),("weekly","ema_order"),("weekly","macd_turn"),
      ("weekly","fib_deep"),("monthly","weekly","ema_order","fib_deep"),("abc_zigzag","ema_cross"),
      ("weekly","no_chop"),("weekly","adx25_dir"),("adx25_dir","ema_order"),("adx_rising","macd_turn"),
      ("weekly","adx_rising"),("weekly","rsi_direction"),("weekly","room"),("weekly","risk_normal"),
      ("weekly","adx20","no_chop"),("weekly","adx25_dir","vol_normal"),("weekly","ema50_200","convergence")]
    extras={"Greek Stocks":[("weekly","liquid"),("weekly","quiet_gap"),("weekly","index_weekly"),("weekly","volume_confirm"),("weekly","ema50_200","liquid"),("weekly","ema50_200","macd_turn","index_weekly")],
      "Forex":[("weekly","vol_normal"),("weekly","vol_trend"),("weekly","adx25_dir","rsi_direction"),("adx25_dir","no_chop"),("weekly","ema_cross","no_chop"),("monthly","weekly","adx25_dir")],
      "Commodities":[("weekly","seasonal"),("weekly","volume_confirm"),("weekly","vol_normal"),("weekly","vol_trend"),("weekly","quiet_gap"),("weekly","adx25_dir","seasonal"),("weekly","adx25_dir","volume_confirm")]}
    return list(dict.fromkeys(common+extras[market]))

def stats(r,cost=BASE):
    v=r["pnl"]-(cost-w.COST);n=len(v);p=v[v>0];l=v[v<0]
    return dict(n=int(n),wins=int(len(p)),win_pct=round(float(100*len(p)/n),3) if n else None,
      mean_pct=round(float(100*v.mean()),5) if n else None,pf=round(float(p.sum()/-l.sum()),4) if len(l) else None,
      payoff=round(float(p.mean()/-l.mean()),4) if len(p) and len(l) else None,
      tickers=int(r.ticker.nunique()))

def qualifies(a,b):
    return all(x["n"]>=n and x["tickers"]>=5 and x["mean_pct"]>0 and (x["pf"] or 0)>=1.2 and (x["payoff"] or 0)>=1.5 for x,n in ((a,50),(b,30)))

def subset(f,q,lo,hi):
    span,entry,side,flags,ex=q
    g=f[(f.span==span)&(f.entry==entry)&(f.date>=lo)&(f.date<hi)]
    if side!="both":g=g[g.direction==side]
    if flags:g=g[g[list(flags)].all(axis=1)]
    # Select positions in chronological order BEFORE dropping positions not closed within this period.
    g=g[["ticker","date","direction","subgroup","bar",ex,ex+"_end",ex+"_date"]].rename(columns={ex:"pnl",ex+"_end":"endbar",ex+"_date":"exit_date"})
    g=g.sort_values(["ticker","bar"]);keep=[];last={}
    for idx,t,b,e in zip(g.index,g.ticker,g.bar,g.endbar):
        if b<=last.get(t,-1):continue
        keep.append(idx);last[t]=e if e>=0 else 10**12
    g=g.loc[keep]
    return g[g.pnl.notna()&(g.exit_date<hi)].copy()

def bootstrap(g):
    if len(g)<20:return None
    d=g.assign(net=g.pnl-(BASE-w.COST),q=g.date.dt.to_period("Q"))
    b=d.assign(win=d.net>0).groupby("q").agg(n=("win","size"),wins=("win","sum"),total=("net","sum")).to_numpy()
    if len(b)<4:return None
    rng=np.random.default_rng(42);k=b[rng.integers(len(b),size=(3000,len(b)))].sum(axis=1)
    return dict(quarters=len(b),win_ci=np.round(np.quantile(100*k[:,1]/k[:,0],[.025,.975]),3).tolist(),mean_ci=np.round(np.quantile(100*k[:,2]/k[:,0],[.025,.975]),5).tolist())

def outcome(f,q):
    a,b,c=[subset(f,q,*p) for p in PERIODS]
    return dict(rule=dict(zip(("span","entry","side","filters","exit"),q)),train=stats(a),validation=stats(b),test=stats(c),
      stress={str(cost):stats(c,cost) for cost in (.001,.003,.006)},bootstrap=bootstrap(c),
      by_year={str(y):stats(g) for y,g in c.groupby(c.date.dt.year)},by_subgroup={str(k):stats(g) for k,g in c.groupby("subgroup")},
      by_side={str(k):stats(g) for k,g in c.groupby("direction")})
def evaluate(f,market):
    for k in (*w.FLAGS,*sub.NEW,*NEW):f[k]=f[k].map(lambda v:str(v).lower() in ("true","1","1.0"))
    for e in w.EXITS:f[e]=pd.to_numeric(f[e],errors="coerce")
    # Keep search restricted to development data. Use a cheap inclusive pre-screen then exact non-overlap.
    dev=f[f.date<PERIODS[1][1]].copy()
    candidates=[];tested=0
    for (span,entry),g in dev.groupby(["span","entry"]):
        for side in ("both","LONG","SHORT"):
            h=g if side=="both" else g[g.direction==side]
            if len(h)<80:continue
            for flags in menu(market):
                j=h[h[list(flags)].all(axis=1)] if flags else h
                if len(j)<80:continue
                for ex in w.EXITS:
                    q=(int(span),entry,side,flags,ex)
                    # Screen only counts, never choose on 2021+ outcomes.
                    if any(((j.date>=lo)&(j.date<hi)&j[ex].notna()&(j[ex+"_date"]<hi)).sum()<n for (lo,hi),n in zip(PERIODS[:2],(50,30))):continue
                    aa,bb=[stats(subset(j,q,*p)) for p in PERIODS[:2]];tested+=1
                    if qualifies(aa,bb):candidates.append((q,aa,bb))
        print("DEV_PROGRESS",market,span,entry,tested,len(candidates),flush=True)
    def score(x):
        _,a,b=x
        return (min(a["win_pct"],b["win_pct"]),min(a["n"],b["n"]),min(a["payoff"],b["payoff"]))
    selected=max(candidates,key=score) if candidates else None
    # Freeze exactly one rule per market based entirely on pre-2021 data.
    res=dict(market=market,events=len(f),tested=tested,qualified=len(candidates),
      baseline=outcome(f,BASELINE),selected=outcome(f,selected[0]) if selected else None)
    if market=="Greek Stocks":res["prior_greek"]=outcome(f,GREEK)
    # H4 diagnostic on selected rule only using recent data, not a basis for selection.
    if selected:
        q=selected[0];lo="2025-03-01";hi=w.END
        g=f[f.h4_available.map(lambda v:str(v).lower() in ("true","1","1.0"))]
        q4=(*q[:3],tuple(q[3])+("h4",),q[4])
        res["h4_diagnostic"]={"covered":stats(subset(g,q,lo,hi)),"aligned":stats(subset(g,q4,lo,hi))}
    return res

def aggregate(market):
    f=pd.read_csv(OUT/"events.csv.gz",parse_dates=["date",*[k+"_date" for k in w.EXITS]])
    coverage=pd.read_csv(OUT/"coverage.csv")
    r=evaluate(f,market)
    r["coverage"]={"requested":len(coverage),"usable":int((coverage.status=="ok").sum())}
    (OUT/"report.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    print("MARKET_REPORT="+json.dumps(r,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("market",choices=MARKETS);a=p.parse_args()
    scan(a.market);aggregate(a.market)
