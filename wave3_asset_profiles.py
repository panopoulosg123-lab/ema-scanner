"""Research-only six asset profiles. Frozen Elliott events, new causal OHLCV filters.
Cross-market references lag by one calendar day, unavailable inputs never pass.
No fundamental/calendar/futures roll data claimed. No live trading or Telegram."""
import argparse,itertools,json,math
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_research as w
import wave3_market_research as m

OUT=Path("asset_profile_results")
MARKETS={
 "US Stocks":("us_rs63","us_cmf","us_high52","us_vix_calm","us_obv","us_bb_expand","us_ichimoku","us_market_trend"),
 "Greek Stocks":("gr_rs20","gr_turnover","gr_liquid_days","gr_gap_stable","gr_vwma","gr_cmf","gr_index_trend","gr_bb_break"),
 "US ETFs":("etf_dual_mom","etf_rs63","etf_liquid","etf_vol_relative","etf_obv","etf_corr_regime","etf_ichimoku","etf_vol_stable"),
 "Commodities":("cmd_dollar","cmd_mom120","cmd_season3","cmd_vol_break","cmd_volume","cmd_channel","cmd_bb_expand","cmd_cmf"),
 "Crypto":("crypto_btc_trend","crypto_rsbtc","crypto_mom7_30","crypto_liquid","crypto_vol_stable","crypto_channel90","crypto_weekday","crypto_bb_expand"),
 "Forex":("fx_dollar","fx_yield_proxy","fx_mom10_60","fx_efficiency","fx_bb_break","fx_ichimoku","fx_atr_stable","fx_range_room"),
}
REFS={"spy":"SPY","greek":"^ATG","vix":"^VIX","dollar":"DX-Y.NYB","yield":"^TNX","btc":"BTC-USD"}
COST=.003
PERIODS=m.PERIODS
CRYPTO_PERIODS=(("2016-01-01","2019-01-01"),("2019-01-01","2021-01-01"),("2021-01-01",w.END))
COMMON=(8,"wave1","both",("monthly","weekly","ema_order","fib_deep"),"r1.5_20")
CONTROLS={"Greek Stocks":m.GREEK,"US Stocks":(8,"wave1","LONG",("ema50_200","convergence"),"r1.5_60"),
 "Commodities":(5,"wave1","LONG",("weekly","fib_deep"),"r2_60")}
def clean(f):
    if f.index.tz is not None:f=f.copy();f.index=f.index.tz_localize(None)
    return f
def references():
    out={}
    for k,t in REFS.items():
        try:
            f=clean(w.download(t))
            if len(f)<250 and k=="greek":f=clean(w.download("GREK"))
            if len(f)<250:raise ValueError("insufficient reference data")
            out[k]=f.Close;print("REFERENCE",k,t,len(f),flush=True)
        except Exception as e:
            if k=="greek":
                try:
                    f=clean(w.download("GREK"))
                    if len(f)>=250:out[k]=f.Close;print("REFERENCE",k,"GREK",len(f),flush=True);continue
                except Exception:pass
            print("REFERENCE_MISSING",k,str(e),flush=True)
    return out
def aligned(ref,index):
    # Shift labels one calendar day before forward filling; never use same-date cross-market close.
    if ref is None:return pd.Series(np.nan,index=index)
    r=ref.copy();r.index=r.index+pd.Timedelta(days=1)
    return r.reindex(index,method="ffill")
def feature_frame(f,market,ticker,refs):
    f=clean(f);c=f.Close;h=f.High;l=f.Low;v=f.Volume if "Volume" in f else pd.Series(np.nan,index=f.index);a=w.averages(f)
    idx=f.index;ret=c.pct_change(fill_method=None);atr=a.atr/c
    bb=c.rolling(20).mean();sd=c.rolling(20).std();width=4*sd/bb
    bb_exp=(width>width.shift().rolling(60,min_periods=40).median())&(width>width.shift(5))
    ich_fast=(h.rolling(9).max()+l.rolling(9).min())/2;ich_slow=(h.rolling(26).max()+l.rolling(26).min())/2
    # cloud already computed at t-26; never use plotted future displacement or Chikou.
    cloud_a=((ich_fast+ich_slow)/2).shift(26);cloud_b=((h.rolling(52).max()+l.rolling(52).min())/2).shift(26)
    spread=(h-l).replace(0,np.nan);mf=((2*c-h-l)/spread).fillna(0)*v
    cmf=mf.rolling(20).sum()/v.rolling(20).sum().replace(0,np.nan)
    obv=(np.sign(c.diff())*v).fillna(0).cumsum();volume_valid=v.rolling(20,min_periods=15).sum()>0
    turn=(c*v).shift().rolling(20,min_periods=15).median()
    rv=ret.rolling(20).std();rvmedian=rv.shift().rolling(252,min_periods=126).median()
    volstable=(rv>=.5*rvmedian)&(rv<=1.5*rvmedian)
    gap=(f.Open-c.shift()).abs()/a.atr.shift();gapstable=gap.rolling(20,min_periods=15).quantile(.9)<1.25
    vwma=(c*v).rolling(20).sum()/v.rolling(20).sum().replace(0,np.nan)
    efficiency=c.diff(20).abs()/c.diff().abs().rolling(20).sum().replace(0,np.nan)
    rv20=v/v.shift().rolling(20,min_periods=15).median().replace(0,np.nan)
    ref={k:aligned(refs.get(k),idx) for k in REFS}
    mom=lambda n:c.pct_change(n,fill_method=None)
    def ref_mom(k,n):return ref[k].pct_change(n,fill_method=None)
    def trend(k,s):return (s*(ref[k]-ref[k].ewm(span=50,adjust=False,min_periods=50).mean())>0)&(s*ref_mom(k,20)>0)
    # Seasonality of subsequent 3-month total return for this calendar month in prior completed years.
    # This is known historical seasonality, not use of current year's future prices.
    seasonal=pd.Series(np.nan,index=idx,dtype=float)
    if market=="Commodities":
        monthly=c.resample("ME").last();future3=monthly.shift(-3)/monthly-1
        for year in sorted(set(idx.year)):
            for mo in range(1,13):
                hist=future3[(future3.index.year<year-1)&(future3.index.year>=year-9)&(future3.index.month==mo)].dropna()
                if len(hist)>=4:seasonal.loc[(idx.year==year)&(idx.month==mo)]=(hist>0).mean()
    out=pd.DataFrame(index=idx)
    for s,side in ((1,"LONG"),(-1,"SHORT")):
        ich=(s*(ich_fast-ich_slow)>0)&(s*(c-cloud_a)>0)&(s*(c-cloud_b)>0)
        bb_break=(c>bb+sd) if s==1 else (c<bb-sd)
        high52=(c>=.9*h.shift().rolling(252,min_periods=200).max()) if s==1 else (c<=1.1*l.shift().rolling(252,min_periods=200).min())
        chan=(c>=.95*h.shift().rolling(60,min_periods=50).max()) if s==1 else (c<=1.05*l.shift().rolling(60,min_periods=50).min())
        chan90=(c>=.85*h.shift().rolling(90,min_periods=75).max()) if s==1 else (c<=1.15*l.shift().rolling(90,min_periods=75).min())
        vol_break=(atr>=atr.shift().rolling(60,min_periods=40).median())&(atr<=atr.shift().rolling(252,min_periods=126).quantile(.9))
        # USD orientation is only valid for a pair with USD as base or quote.
        pair=ticker.replace("=X","")
        orient=1 if pair.startswith("USD") else (-1 if pair.endswith("USD") else 0)
        usd_dir=trend("dollar",s*orient) if orient else pd.Series(False,index=idx)
        yield_dir=(s*orient*ref["yield"].diff(20)>0) if orient else pd.Series(False,index=idx)
        # Relative ETF volatility/correlation to broad US equity proxy is a hypothesis, not tracking error.
        spyret=ref["spy"].pct_change(fill_method=None);spyvol=spyret.rolling(20).std()
        corr=ret.rolling(60,min_periods=45).corr(spyret)
        specs={
          "US Stocks": dict(us_rs63=s*(mom(63)-ref_mom("spy",63))>0,us_cmf=s*cmf>.05,us_high52=high52,
             us_vix_calm=(ref["vix"]<ref["vix"].shift().rolling(252,min_periods=126).median()) if s==1 else (ref["vix"]>ref["vix"].shift().rolling(252,min_periods=126).median()),
             us_obv=(s*obv.diff(20)>0)&volume_valid,us_bb_expand=bb_exp&bb_break,us_ichimoku=ich,us_market_trend=trend("spy",s)),
          "Greek Stocks":dict(gr_rs20=s*(mom(20)-ref_mom("greek",20))>0,gr_turnover=(turn>=100000)&(turn>turn.shift().rolling(120,min_periods=60).median()),
             gr_liquid_days=(v.shift().rolling(20,min_periods=20).min()>0)&(turn>=100000),gr_gap_stable=gapstable,
             gr_vwma=s*(c-vwma)>0,gr_cmf=s*cmf>.05,gr_index_trend=trend("greek",s),gr_bb_break=bb_break&bb_exp),
          "US ETFs":dict(etf_dual_mom=(s*mom(60)>0)&(s*mom(120)>0),etf_rs63=s*(mom(63)-ref_mom("spy",63))>0,
             etf_liquid=turn>=1000000,etf_vol_relative=(rv<=1.5*spyvol)&(spyvol>0),etf_obv=(s*obv.diff(20)>0)&volume_valid,
             etf_corr_regime=(corr>=.3)&trend("spy",s),etf_ichimoku=ich,etf_vol_stable=volstable),
          "Commodities":dict(cmd_dollar=trend("dollar",-s),cmd_mom120=s*mom(120)>0,cmd_season3=seasonal>=.625 if s==1 else seasonal<=.375,
             cmd_vol_break=vol_break,cmd_volume=rv20>=1.2,cmd_channel=chan,cmd_bb_expand=bb_exp&bb_break,cmd_cmf=s*cmf>.05),
          "Crypto":dict(crypto_btc_trend=trend("btc",s),crypto_rsbtc=s*(mom(30)-ref_mom("btc",30))>0,
             crypto_mom7_30=(s*mom(7)>0)&(s*mom(30)>0),crypto_liquid=turn>=1000000,crypto_vol_stable=volstable,
             crypto_channel90=chan90,crypto_weekday=pd.Series(idx.dayofweek<5,index=idx),crypto_bb_expand=bb_break&bb_exp),
          "Forex":dict(fx_dollar=usd_dir,fx_yield_proxy=yield_dir,fx_mom10_60=(s*mom(10)>0)&(s*mom(60)>0),
             fx_efficiency=efficiency>=.35,fx_bb_break=bb_break&bb_exp,fx_ichimoku=ich,fx_atr_stable=volstable,
             fx_range_room=(c-l.shift().rolling(20).min()>=1.5*a.atr) if s==-1 else (h.shift().rolling(20).max()-c>=1.5*a.atr))
        }[market]
        for k,value in specs.items():out[k+"_"+side]=value.fillna(False).astype(bool)
    return out

def match(f,g,feat):
    f=clean(f);index={d:i for i,d in enumerate(f.index)};keep=[];g=g.copy()
    # Vectorized structure verification per span, using same original wave anchors.
    for span,z in g.groupby("span"):
        snap=list(w.structure(f,int(span)))
        for row in z.itertuples():
            i=index.get(row.date,-1)
            if i<0 or snap[i] is None:continue
            aa,bb,cc,sg,*_=snap[i]
            if (sg==1)!=(row.direction=="LONG"):continue
            if np.allclose([aa[2],bb[2],cc[2]],[row.origin,row.wave1,row.wave2],rtol=.0002,atol=.00001):keep.append(row.Index)
    g=g.loc[keep].copy()
    y=feat.reindex(pd.DatetimeIndex(g.date)).reset_index(drop=True);long=g.direction.to_numpy()=="LONG"
    for k in MARKETS[g.market.iloc[0]] if len(g) else ():
        g[k]=np.where(long,y[k+"_LONG"].fillna(False),y[k+"_SHORT"].fillna(False))
    return g

def scan(shard):
    f=pd.read_csv("prior/events.csv.gz",parse_dates=["date",*[k+"_date" for k in w.EXITS]])
    refs=references();rows=[];cover=[]
    for i,(ticker,g) in enumerate(f.groupby("ticker"),1):
        market=g.market.iloc[0]
        if market not in MARKETS:continue
        try:
            p=w.download(ticker)
            z=match(p,g,feature_frame(p,market,ticker,refs));rows.append(z)
            cover.append(dict(ticker=ticker,market=market,requested=len(g),matched=len(z),status="ok"))
        except Exception as e:cover.append(dict(ticker=ticker,market=market,requested=len(g),matched=0,status="error",error=str(e)))
        if i%10==0:print("PROFILE_SCAN",shard,i,flush=True)
    OUT.mkdir(exist_ok=True)
    pd.DataFrame(cover).to_csv(OUT/"coverage.csv",index=False)
    (OUT/"refs.json").write_text(json.dumps({k:len(v) for k,v in refs.items()}))
    if not rows:raise RuntimeError("no event data")
    # Keep one file per market, so downstream jobs load only their own rows.
    full=pd.concat(rows,ignore_index=True)
    for market,g in full.groupby("market"):
        cols=["ticker","market","date","direction","span","entry","bar","risk_pct",*w.FLAGS,*w.EXITS,*[k+"_end" for k in w.EXITS],*[k+"_date" for k in w.EXITS],*MARKETS[market]]
        g[cols].to_csv(OUT/(market.replace(" ","_")+".csv.gz"),index=False,compression="gzip")

def stats(g,cost=COST):
    return m.stats(g,cost)
def subset(f,q,lo,hi):
    span,entry,side,flags,ex=q
    g=f[(f.span==span)&(f.entry==entry)&(f.date>=lo)&(f.date<hi)]
    if side!="both":g=g[g.direction==side]
    if flags:g=g[g[list(flags)].all(axis=1)]
    g=g[["ticker","date","direction","bar",ex,ex+"_end",ex+"_date"]].rename(columns={ex:"pnl",ex+"_end":"endbar",ex+"_date":"exit_date"}).sort_values(["ticker","bar"])
    keep=[];last={}
    for i,t,b,e in zip(g.index,g.ticker,g.bar,g.endbar):
        if b<=last.get(t,-1):continue
        keep.append(i);last[t]=e if e>=0 else 10**12
    g=g.loc[keep]
    return g[g.pnl.notna()&(g.exit_date<hi)].copy()
def rule(q):return dict(zip(("span","entry","side","filters","exit"),q))
def detail(f,q,periods):
    a,b,c=[subset(f,q,*p) for p in periods]
    return dict(rule=rule(q),train=stats(a),validation=stats(b),test=stats(c),
                stress={str(t):stats(c,t) for t in (.001,.003,.006)},bootstrap=m.bootstrap(c),
                yearly={str(y):stats(g) for y,g in c.groupby(c.date.dt.year)})
def eligible(a,b,nmin):
    return all(x["n"]>=n and x["tickers"]>=5 and x["mean_pct"] is not None and x["mean_pct"]>0 and (x["pf"] or 0)>=1.2 and (x["payoff"] or 0)>=1.5 for x,n in zip((a,b),nmin))
def evaluate(f,market):
    flags=MARKETS[market];periods=CRYPTO_PERIODS if market=="Crypto" else PERIODS
    nmin=(100,75) if market in ("US Stocks","US ETFs") else (50,30)
    for k in (*w.FLAGS,*flags):f[k]=f[k].map(lambda v:str(v).lower() in ("true","1","1.0"))
    for k in w.EXITS:f[k]=pd.to_numeric(f[k],errors="coerce")
    control=CONTROLS.get(market,COMMON)
    # All eight singles, all 28 pairs; additionally combinations with weekly trend.
    combos=[(k,) for k in flags]+list(itertools.combinations(flags,2))
    combos+= [("weekly",*x) for x in combos]
    dev=f[f.date<periods[1][1]].copy()
    pre=[];tested=0;flag_tested={k:0 for k in flags}
    for (span,entry),g in dev.groupby(["span","entry"]):
        n=len(g);dates=g.date.to_numpy(dtype="datetime64[ns]");ret=g[w.EXITS].to_numpy(float)-(COST-w.COST)
        ed=g[[k+"_date" for k in w.EXITS]].to_numpy(dtype="datetime64[ns]")
        M=len(w.EXITS);pack=[]
        for lo,hi in periods[:2]:
            si=(dates>=np.datetime64(lo))&(dates<np.datetime64(hi))
            v=np.isfinite(ret)&(ed<np.datetime64(hi))&si[:,None];rr=np.where(v,ret,0)
            pack.append((si,np.concatenate([v,v&(rr>0),rr,np.maximum(rr,0),np.maximum(-rr,0)],axis=1).astype(np.float32)))
        mm=np.stack([g[list(k)].all(axis=1).to_numpy() for k in combos])
        for side in ("both","LONG","SHORT"):
            gate=np.ones(n,bool) if side=="both" else (g.direction==side).to_numpy()
            ix=[np.flatnonzero(gate&p[0]) for p in pack]
            if any(len(x)<n0 for x,n0 in zip(ix,nmin)):continue
            keep=np.flatnonzero((mm[:,ix[0]].sum(1)>=nmin[0])&(mm[:,ix[1]].sum(1)>=nmin[1]))
            if not len(keep):continue
            aa,bb=[mm[keep][:,j].astype(np.float32)@p[1][j] for j,p in zip(ix,pack)]
            def fast(x,j):
                n,win,total,pos,neg=[float(x[j+M*k]) for k in range(5)]
                if n<=0:return None
                return dict(n=int(round(n)),win_pct=100*win/n,mean_pct=100*total/n,pf=pos/neg if neg>0 else 0,payoff=(pos/win)/(neg/(n-win)) if neg>0 and win>0 and n>win else 0)
            for ii,ci in enumerate(keep):
                for j,ex in enumerate(w.EXITS):
                    a,b=fast(aa[ii],j),fast(bb[ii],j)
                    if a is None or b is None or a["n"]<nmin[0] or b["n"]<nmin[1]:continue
                    tested+=1
                    for k in combos[ci]:
                        if k in flag_tested:flag_tested[k]+=1
                    if min(a["mean_pct"],b["mean_pct"])<=0 or min(a["pf"],b["pf"])<1.1 or min(a["payoff"],b["payoff"])<1.3:continue
                    q=(int(span),entry,side,combos[ci],ex)
                    pre.append((q,a,b))
        print("PROFILE_DEV",market,span,entry,tested,len(pre),flush=True)
    # Exact non-overlap on a fixed diverse shortlist chosen by development only.
    menu={}
    for side in ("both","LONG","SHORT"):
        pool=[x for x in pre if x[0][2]==side]
        for obj in ("win","expectancy"):
            def key(x):
                a,b=x[1:];win=min(a["win_pct"],b["win_pct"]);mean=min(a["mean_pct"],b["mean_pct"])
                return (win,mean) if obj=="win" else (mean,win)
            for x in sorted(pool,key=key,reverse=True)[:12]:menu[x[0]]=x
    # Include highest-ranked candidate per new filter for diversity.
    for k in flags:
        pool=[x for x in pre if k in x[0][3]]
        if pool:
            x=max(pool,key=lambda x:(min(x[1]["win_pct"],x[2]["win_pct"]),min(x[1]["mean_pct"],x[2]["mean_pct"])))
            menu[x[0]]=x
    finalists=[]
    for q in menu:
        a,b=[stats(subset(dev,q,*p)) for p in periods[:2]]
        if eligible(a,b,nmin):finalists.append((q,a,b))
    selected=max(finalists,key=lambda x:(min(x[1]["win_pct"],x[2]["win_pct"]),min(x[1]["n"],x[2]["n"]))) if finalists else None
    # Individual and pair ablations on the SAME fixed control, not test-selected.
    fixed=[]
    for extra in [()]+[(k,) for k in flags]+list(itertools.combinations(flags,2)):
        q=(*control[:3],tuple(dict.fromkeys((*control[3],*extra))),control[4])
        a,b=[stats(subset(dev,q,*p)) for p in periods[:2]]
        fixed.append((q,a,b,extra))
    fixed_eligible=[x for x in fixed[1:] if eligible(x[1],x[2],nmin)]
    fixed_best=max(fixed_eligible,key=lambda x:(min(x[1]["win_pct"],x[2]["win_pct"]),min(x[1]["n"],x[2]["n"]))) if fixed_eligible else None
    result=dict(market=market,events=len(f),tickers=int(f.ticker.nunique()),periods=periods,min_counts=nmin,filters=list(flags),
        flag_hits={k:int(f[k].sum()) for k in flags},flag_tested=flag_tested,tested=tested,prequalified=len(pre),shortlist=len(menu),qualified=len(finalists),
        baseline=detail(f,COMMON,periods),control=detail(f,control,periods),selected=detail(f,selected[0],periods) if selected else None,
        fixed_selected=detail(f,fixed_best[0],periods) if fixed_best else None,
        fixed_individuals=[dict(extra=list(x[3]),**detail(f,x[0],periods)) for x in fixed[1:9]],fixed_pairs_evaluated=28)
    if selected:
        q=selected[0];result["selected_ablation"]=[dict(removed=k,**detail(f,(*q[:3],tuple(x for x in q[3] if x!=k),q[4]),periods)) for k in q[3]]
    return result

def aggregate(market):
    parts=sorted(Path("profile_parts").glob("profile-shard-*"))
    if len(parts)!=16:raise RuntimeError("missing shards")
    covers=pd.concat([pd.read_csv(x/"coverage.csv") for x in parts],ignore_index=True)
    cv=covers[covers.market==market]
    paths=[x/(market.replace(" ","_")+".csv.gz") for x in parts];paths=[x for x in paths if x.exists()]
    f=pd.concat([pd.read_csv(x,parse_dates=["date",*[k+"_date" for k in w.EXITS]]) for x in paths],ignore_index=True)
    f=f.drop_duplicates(["ticker","date","span","entry"],keep="first")
    r=evaluate(f,market)
    r["coverage"]={"input_tickers":int(cv.ticker.nunique()),"matched_tickers":int((cv.matched>0).sum()),"requested_events":int(cv.requested.sum()),"matched_events":len(f)}
    r["references_by_shard"]={p.name:json.loads((p/"refs.json").read_text()) for p in parts}
    OUT.mkdir(exist_ok=True)
    (OUT/"report.json").write_text(json.dumps(r,indent=2,allow_nan=False))
    cv.to_csv(OUT/"coverage.csv",index=False)
    # Log compact summary; full ablations in artifact.
    brief={k:v for k,v in r.items() if k not in ("fixed_individuals","references_by_shard","selected_ablation")}
    brief["fixed_individuals"]=[{"extra":x["extra"],"test":x["test"]} for x in r["fixed_individuals"]]
    brief["selected_ablation"]=[{"removed":x["removed"],"test":x["test"]} for x in r.get("selected_ablation",[])]
    print("PROFILE_REPORT="+json.dumps(brief,separators=(",",":"),allow_nan=False),flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["scan","aggregate"]);p.add_argument("--shard",type=int,default=0);p.add_argument("--market",choices=MARKETS);a=p.parse_args()
    scan(a.shard) if a.mode=="scan" else aggregate(a.market)
