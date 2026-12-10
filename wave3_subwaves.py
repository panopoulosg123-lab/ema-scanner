"""Research-only nested Elliott structure quality and trend tests on prior wave candidates."""
import argparse,itertools,json,bisect
from pathlib import Path
import numpy as np
import pandas as pd
import wave3_research as w
OUT=Path("subwave_results")
NEW=("five","five_exact","abc","abc_zigzag","fib_core","fib_tight","ema_cross","ema_order_full","ema_converge","adx","slope","strength","volume_confirm","no_chop","rr_room","depth_ok")
EXITS=w.EXITS
N=16
def path_for(points,left,right,sign,legs):
    # Confirmed internal pivots only; endpoints from confirmed parent pivots.
    # Convert price to signed orientation, collapse consecutive same-side extremes.
    s=[(left[1],sign*left[2],-1)]
    seq,indices=points
    for kind,j,p in seq[bisect.bisect_right(indices,left[1]):bisect.bisect_left(indices,right[1])]:
        if left[1]<j<right[1]:
            k=kind*sign;v=sign*p
            if s[-1][2]==k:
                if len(s)>1 and k*(v-s[-1][1])>0:s[-1]=(j,v,k)
            else:s.append((j,v,k))
    end=(right[1],sign*right[2],1 if legs%2 else -1)
    if s[-1][2]==end[2]:s[-1]=end
    else:s.append(end)
    if s[0][0]!=left[1]:return None,False
    exact=len(s)==legs+1
    # Merge least-amplitude internal swing pairs, preserving endpoint pivots.
    while len(s)>legs+1:
        if len(s)<4:break
        j=min(range(1,len(s)-2),key=lambda j:abs(s[j+1][1]-s[j][1]))
        del s[j:j+2]
    if len(s)!=legs+1:return None,exact
    return np.array([a[1] for a in s]),exact
def five_valid(p):
    if p is None:return False
    a,b,c,d,e,f=p
    u,v,z=b-a,d-c,f-e
    return bool(u>0 and v>0 and z>0 and a<c<b and b<e<d and d>b and f>d and v>=min(u,z))
def abc_valid(p):
    if p is None:return False,False
    a,b,c,d=p
    valid=bool(b>a and a<c<b and d>c and d>a)
    zig=bool(valid and d>=b and .382<=(b-c)/(b-a)<=.886)
    return valid,zig
def nested(f,rows):
    if f.index.tz is not None:f=f.copy();f.index=f.index.tz_localize(None)
    a=w.averages(f);c=f.Close;h=f.High;l=f.Low
    up=h.diff();down=-l.diff();p=up.where((up>down)&(up>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean();m=down.where((down>up)&(down>0),0).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    adx=(100*(p-m).abs()/(p+m).replace(0,np.nan)).ewm(alpha=1/14,adjust=False,min_periods=14).mean()
    efficiency=c.diff(20).abs()/c.diff().abs().rolling(20).sum().replace(0,np.nan)
    e8,e21,e50,e200=[a[k] for k in ("e8","e21","e50","e200")]
    spread=(e50-e200).abs()/c
    rvol=f.Volume/f.Volume.shift().rolling(20,min_periods=15).mean() if "Volume" in f else pd.Series(np.nan,index=f.index)
    indicator=pd.DataFrame({"e8":e8,"e21":e21,"e50":e50,"e200":e200,"hist":a["hist"],"adx":adx,"eff":efficiency,"spread":spread,"rvol":rvol,"atr":a.atr})
    arr=indicator.to_numpy(float);ix={k:i for i,k in enumerate(indicator.columns)}
    def val(i,k):return arr[i,ix[k]]
    rows=rows.copy();out=[];cache={}
    micro={}
    for n in (1,2,3):
        seq=list(w.pivots(f,n).values());micro[n]=(seq,[p[1] for p in seq])
    positions={v:i for i,v in enumerate(f.index)}
    for span,sub in rows.groupby("span"):
        span=int(span);snap=list(w.structure(f,span));inner=[x for x in (1,2,3) if x<span]
        # At time i, internal pivots are known: all interior points are strictly before the
        # confirmed parent wave2 pivot, and inner confirmation delay is smaller than span.
        for r in sub.itertuples(index=False):
            i=positions.get(r.date,-1)
            if i<200 or not snap[i]:continue
            z,p1,p2,sign,ratio,ia,known=snap[i]
            if not np.allclose([z[2],p1[2],p2[2]],[r.origin,r.wave1,r.wave2],rtol=.0002,atol=.00001):continue
            key=(span,z[1],p1[1],p2[1])
            if key not in cache:
                fv=fe=av=az=False
                for n in inner:
                    pp,exact=path_for(micro[n],z,p1,sign,5)
                    v=five_valid(pp);fv|=v;fe|=v and exact
                    abc,_=path_for(micro[n],p1,p2,-sign,3)
                    v1,v2=abc_valid(abc);av|=v1;az|=v2
                cache[key]=(fv,fe,av,az)
            fv,fe,av,az=cache[key]
            risk=float(r.risk_pct);atr=val(i,"atr");close=float(c.iloc[i])
            if not np.isfinite(atr) or atr<=0:continue
            es=sign*(val(i,"e8")-val(i,"e21"));old=sign*(val(max(0,i-5),"e8")-val(max(0,i-5),"e21"))
            full=es>0 and sign*(val(i,"e21")-val(i,"e50"))>0 and sign*(val(i,"e50")-val(i,"e200"))>0
            d=dict(five=fv,five_exact=fe,abc=av,abc_zigzag=az,fib_core=.382<=ratio<=.786,fib_tight=.5<=ratio<=.618,
                ema_cross=es>0 and old<=0,ema_order_full=full,ema_converge=val(i,"spread")<=.03 or val(i,"spread")<val(i-10,"spread"),
                adx=val(i,"adx")>=25,slope=sign*(val(i,"e50")-val(i-10,"e50"))>0 and sign*(val(i,"e200")-val(i-20,"e200"))>0,
                strength=sign*(close-c.iloc[i-3])>=atr and sign*(val(i,"hist")-val(i-2,"hist"))>0,
                volume_confirm=val(i,"rvol")>=1.5,no_chop=val(i,"eff")>=.25,
                rr_room=sign*(close-p2[2])<=2.5*atr,depth_ok=ia>=3 and .382<=ratio<=.786)
            # Fixed quality score; not a calibrated probability. No results involved.
            score=20*fv+10*av+10*d["fib_core"]+5*d["fib_tight"]+10*bool(r.weekly)+5*bool(r.monthly)+10*full+5*d["ema_converge"]+5*d["slope"]+10*d["strength"]+5*d["no_chop"]+5*d["volume_confirm"]
            out.append(dict(ticker=r.ticker,date=r.date,span=span,entry=r.entry,quality=score,**d))
    return pd.DataFrame(out,columns=["ticker","date","span","entry","quality",*NEW])
def scan(shard):
    f=pd.read_csv("prior/events.csv.gz",parse_dates=["date",*[k+"_date" for k in EXITS]])
    # Work on the exact frozen historical candidate universe. Missing filters never count as passes.
    for k in w.FLAGS:f[k]=f[k].map(lambda v:str(v).lower() in ("true","1","1.0"))
    out=[];errors=[]
    for i,(ticker,g) in enumerate(f.groupby("ticker"),1):
        try:
            p=w.download(ticker)
            z=nested(p,g)
            merged=g.merge(z,on=["ticker","date","span","entry"],how="inner",validate="one_to_one")
            out.append(merged)
            errors.append({"ticker":ticker,"requested":len(g),"matched":len(merged)})
        except Exception as e:errors.append({"ticker":ticker,"requested":len(g),"matched":0,"error":str(e)})
        if i%10==0:print("SUBWAVE_PROGRESS",shard,i,flush=True)
    OUT.mkdir(exist_ok=True)
    if not out:raise RuntimeError("No matching events")
    pd.concat(out,ignore_index=True).to_csv(OUT/"events.csv.gz",index=False,compression="gzip")
    pd.DataFrame(errors).to_csv(OUT/"coverage.csv",index=False)

def aggregate():
    parts=sorted(Path("sub_parts").glob("subwave-shard-*"))
    if len(parts)!=N:raise RuntimeError("Missing shards")
    cv=pd.concat([pd.read_csv(x/"coverage.csv") for x in parts],ignore_index=True)
    df=pd.concat([pd.read_csv(x/"events.csv.gz",parse_dates=["date",*[k+"_date" for k in EXITS]]) for x in parts],ignore_index=True)
    if df.empty:raise RuntimeError("No matching events")
    for k in (*w.FLAGS,*NEW):df[k]=df[k].map(lambda v:str(v).lower() in ("true","1","1.0"))
    train_dates=[("2007-01-01","2016-01-01"),("2016-01-01","2021-01-01"),("2021-01-01",w.END)]
    masks=[(),("five",),("five_exact",),("five","abc"),("five_exact","abc_zigzag"),("five","abc","fib_core"),("five","abc","fib_tight"),("five","abc","weekly"),("five","abc","ema_order_full"),("five","abc","adx","no_chop")]
    masks+=list(itertools.combinations(NEW,1))+list(itertools.combinations(NEW,2))
    masks += [("five",k,"weekly") for k in NEW if k not in ("five","five_exact")]+[("five","abc",k) for k in NEW if k not in ("five","abc")]
    masks += [("monthly","weekly","five","abc","fib_core"),("weekly","ema_order_full","strength","no_chop"),("weekly","ema_cross","ema_converge","adx"),("weekly","ema50_200","macd_turn","five"),("ema50_200","convergence","five"),("weekly","ema50_200","macd_turn"),("ema50_200","convergence")]
    masks=list(dict.fromkeys(masks))
    candidates=[];tested=0
    M=len(EXITS);cost=.003
    for (span,entry),f in df.groupby(["span","entry"],sort=True):
        n=len(f);dates=f.date.to_numpy(dtype="datetime64[ns]");risk=f.risk_pct.to_numpy(float)
        ret=f[EXITS].to_numpy(float)-(.003-w.COST);ed=f[[k+"_date" for k in EXITS]].to_numpy(dtype="datetime64[ns]")
        names=[" & ".join(k) or "none" for k in masks]+["score_"+str(t) for t in (50,60,70,75,80,85,90)]
        mm=np.stack([f[list(k)].all(axis=1).to_numpy() if k else np.ones(n,bool) for k in masks]+[(f.quality>=t).to_numpy() for t in (50,60,70,75,80,85,90)])
        packs=[]
        for lo,hi in train_dates:
            si=(dates>=np.datetime64(lo))&(dates<np.datetime64(hi))
            v=np.isfinite(ret)&(ed<np.datetime64(hi))&si[:,None];rr=np.where(v,ret,0)
            pack=np.concatenate([v,v&(rr>0),rr,np.maximum(rr,0),np.maximum(-rr,0),rr/risk[:,None]],axis=1).astype(np.float32)
            packs.append((si,pack))
        gates={"all":np.ones(n,bool)}
        for side in ("LONG","SHORT"):gates[side]=(f.direction==side).to_numpy()
        for market in sorted(f.market.unique()):
            g=(f.market==market).to_numpy();gates[market]=g
            for side in ("LONG","SHORT"):gates[market+"/"+side]=g&gates[side]
        for gate,g in gates.items():
            idx=[np.flatnonzero(g&p[0]) for p in packs]
            if len(idx[0])<200 or len(idx[1])<100:continue
            keep=np.flatnonzero((mm[:,idx[0]].sum(1)>=200)&(mm[:,idx[1]].sum(1)>=100))
            if not len(keep):continue
            aa,bb,cc=[mm[keep][:,j].astype(np.float32)@p[1][j] for j,p in zip(idx,packs)]
            def st(x,j):
                n,win,total,pos,neg,r=[float(x[j+M*k]) for k in range(6)]
                return dict(n=int(round(n)),wins=int(round(win)),win_pct=round(100*win/n,3) if n else None,mean_pct=round(100*total/n,5) if n else None,pf=round(pos/neg,4) if neg>0 else None,mean_r=round(r/n,5) if n else None,payoff=round((pos/win)/(neg/(n-win)),4) if neg>0 and win>0 and n>win else None)
            for k,ci in enumerate(keep):
                for j,ex in enumerate(EXITS):
                    if aa[k,j]<200 or bb[k,j]<100:continue
                    tested+=1;a,b=st(aa[k],j),st(bb[k],j)
                    if not w.adequate(a) or not w.adequate(b):continue
                    candidates.append(dict(span=int(span),entry=entry,gate=gate,filters=names[ci],exit=ex,train=a,validation=b,test=st(cc[k],j)))
        print("SUB_GROUP",span,entry,n,tested,flush=True)
    def score(q,objective):
        a,b=q["train"],q["validation"];z=min(a["win_pct"],b["win_pct"]);r=min(a["mean_r"],b["mean_r"])
        return (z,r) if objective=="win" else (r,z)
    def select(q):
        f=df[(df.span==q["span"])&(df.entry==q["entry"])]
        gate=q["gate"];s=q["filters"]
        if gate in ("LONG","SHORT"):f=f[f.direction==gate]
        elif gate!="all":
            g=gate.split("/");f=f[f.market==g[0]]
            if len(g)>1:f=f[f.direction==g[1]]
        if s.startswith("score_"):f=f[f.quality>=int(s.split("_")[1])]
        elif s!="none":f=f[f[s.split(" & ")].all(axis=1)]
        return f
    def metrics(f,ex,cost=.003):
        returns=f[ex].to_numpy(float)-(cost-w.COST)
        s=w.stat(returns,f.risk_pct.to_numpy(float));wins=returns[returns>0];loss=returns[returns<0]
        s["payoff"]=round(float(wins.mean()/(-loss.mean())),4) if len(wins) and len(loss) else None
        return s
    def nonoverlap(f,ex):
        f=f.sort_values(["ticker","bar"]);until={};keep=[]
        for i,t,b,e in zip(f.index,f.ticker,f.bar,f[ex+"_end"]):
            if b<=until.get(t,-1):continue
            keep.append(i);until[t]=e
        return f.loc[keep]
    def detail(q):
        f=select(q);ex=q["exit"];f=f[f[ex].notna()]
        a=[]
        for lo,hi in train_dates:
            x=f[(f.date>=lo)&(f.date<hi)&(f[ex+"_date"]<hi)]
            a.append(nonoverlap(x,ex))
        return dict(strategy=q,train=metrics(a[0],ex),validation=metrics(a[1],ex),test=metrics(a[2],ex),yearly={str(y):metrics(g,ex) for y,g in a[2].groupby(a[2].date.dt.year)},stress={str(c):metrics(a[2],ex,c) for c in (.002,.003,.004,.006)})
    # Rank by pre-2021 data only, then recompute finalists after removing overlaps.
    menu={}
    for objective in ("win","expectancy"):
        for gate in sorted({q["gate"] for q in candidates}):
            pool=[q for q in candidates if q["gate"]==gate]
            for q in sorted(pool,key=lambda q:score(q,objective),reverse=True)[:3]:
                menu[json.dumps([q[k] for k in ("span","entry","gate","filters","exit")])]=q
    detailed=[detail(q) for q in menu.values()]
    eligible=[x for x in detailed if x["train"]["n"]>=100 and x["validation"]["n"]>=75 and w.adequate(x["train"]) and w.adequate(x["validation"])]
    def best(obj,pool):
        return max(pool,key=lambda x:score(x,obj)) if pool else None
    strict=[x for x in eligible if x["strategy"]["filters"].startswith("score_") or "five" in x["strategy"]["filters"] or "abc" in x["strategy"]["filters"]]
    robust=[x for x in eligible if min(x["train"]["win_pct"],x["validation"]["win_pct"])>=75 and x["test"]["n"]>=100 and x["test"]["win_pct"]>=75 and w.adequate(x["test"]) and (x["test"]["payoff"] or 0)>=1.5]
    # Frozen previous-policy controls on the identical matched input; no tuning.
    controls=[dict(span=3,entry="wave1",gate="Greek Stocks",filters="weekly & ema50_200 & macd_turn",exit="r3_60"),dict(span=8,entry="wave1",gate="US Stocks/LONG",filters="ema50_200 & convergence",exit="r1.5_60")]
    report=dict(requested=int(cv.requested.sum()),matched=len(df),coverage_pct=round(100*len(df)/cv.requested.sum(),3),tested=tested,qualified=len(candidates),finalists=len(eligible),strict_finalists=len(strict),robust_75_count=len(robust),flags={k:int(df[k].sum()) for k in NEW},quality_counts={str(t):int((df.quality>=t).sum()) for t in (50,60,70,75,80,85,90)},best_win=best("win",eligible),best_expectancy=best("expectancy",eligible),best_strict_win=best("win",strict),best_strict_expectancy=best("expectancy",strict),controls=[detail(q) for q in controls],by_gate={g:best("expectancy",[x for x in eligible if x["strategy"]["gate"]==g]) for g in sorted({x["strategy"]["gate"] for x in eligible})})
    OUT.mkdir(exist_ok=True)
    (OUT/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
    pd.DataFrame(candidates).to_csv(OUT/"candidates.csv.gz",index=False,compression="gzip")
    cv.to_csv(OUT/"coverage.csv",index=False)
    print("SUBWAVE_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("mode",choices=["scan","aggregate"]);p.add_argument("--shard",type=int,default=0);a=p.parse_args()
    scan(a.shard) if a.mode=="scan" else aggregate()
