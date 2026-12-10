"""Research-only historical leader audit. Compare frozen Elliott rules on a common sample.
Retrospective selection is NOT an independent test or a probability forecast."""
import argparse,ast,itertools,json
from pathlib import Path
import numpy as np
import pandas as pd
from numba import njit
import wave3_research as w
import wave3_asset_profiles as p
import wave3_subwaves as sub
import wave3_market_research as m
OUT=Path("champion_results")
KEY=["ticker","date","span","entry"]
COST=.003
QUALITY=tuple("score_"+str(n) for n in (50,60,70,75,80,85,90))
BASE_FLAGS=tuple(w.FLAGS)+tuple(sub.NEW)+QUALITY
def load_data(market):
    frames=[]
    for part in sorted(Path("profile_parts").glob("profile-shard-*")):
        path=part/(market.replace(" ","_")+".csv.gz")
        if not path.exists():continue
        s=Path("sub_parts")/part.name.replace("profile-","subwave-")/"events.csv.gz"
        a=pd.read_csv(path,parse_dates=["date",*[k+"_date" for k in w.EXITS]])
        b=pd.read_csv(s,usecols=KEY+["market","quality",*sub.NEW],parse_dates=["date"])
        b=b[b.market==market].drop(columns="market")
        z=a.merge(b,on=KEY,how="inner",validate="one_to_one");frames.append(z)
    f=pd.concat(frames,ignore_index=True)
    for k in (*w.FLAGS,*sub.NEW,*p.MARKETS[market]):f[k]=f[k].map(lambda v:str(v).lower() in ("true","1","1.0"))
    for k in QUALITY:f[k]=f.quality>=int(k.split("_")[1])
    return f
def menu(market):
    allowed=set((*BASE_FLAGS,*p.MARKETS[market]));out={}
    def add(q,source):
        span,entry,side,flags,ex=q
        if not set(flags)<=allowed or "h4" in flags or ex not in w.EXITS:return
        if side not in ("both","LONG","SHORT"):return
        q=(int(span),entry,side,tuple(sorted(set(flags))),ex)
        out.setdefault(q,set()).add(source)
    for path,source in (("wave_prior/candidates.csv.gz","original Elliott"),("sub_prior/candidates.csv.gz","nested Elliott")):
        a=pd.read_csv(path)
        for r in a.itertuples(index=False):
            if getattr(r,"h4_study",False) or r.gate not in ("all","LONG","SHORT",market,market+"/LONG",market+"/SHORT"):continue
            side=r.gate.split("/")[-1] if r.gate.split("/")[-1] in ("LONG","SHORT") else "both"
            flags=() if r.filters=="none" else tuple(r.filters.split(" & "))
            add((r.span,r.entry,side,flags,r.exit),source)
    # Revisit every implemented market-profile combination, not merely its reported winner.
    flags=p.MARKETS[market]
    combinations=[(k,) for k in flags]+list(itertools.combinations(flags,2))
    combinations += [("weekly",*x) for x in combinations]
    for span,entry,side,fs,ex in itertools.product(w.SPANS,w.ENTRIES,("both","LONG","SHORT"),combinations,w.EXITS):
        add((span,entry,side,fs,ex),"asset profile")
    control=p.CONTROLS.get(market,p.COMMON)
    for q in (p.COMMON,control):
        add(q,"prior control")
        for side in ("both","LONG","SHORT"):add((*q[:2],side,q[3],q[4]),"prior control by direction")
    for extra in [()]+[(k,) for k in flags]+list(itertools.combinations(flags,2)):
        for side in ("both","LONG","SHORT") if control[2]=="both" else (control[2],):
            add((*control[:2],side,(*control[3],*extra),control[4]),"control enhancement")
    # Explicit known controls/market research, including targeted candidates using supported flags.
    if market in m.MARKETS:
        for span,entry,side,fs,ex in itertools.product(w.SPANS,w.ENTRIES,("both","LONG","SHORT"),m.menu(market),w.EXITS):
            add((span,entry,side,fs,ex),"targeted market menu")
    return out
@njit(cache=True)
def exact(bits,tickers,bars,directions,period,returns,ends,closed,req,sides,exits):
    # Output [N,wins,positive sum,negative absolute sum,unique symbols] for each period.
    result=np.zeros((len(req),3,5),dtype=np.float64)
    for z in range(len(req)):
        mask=req[z];side=sides[z];ex=exits[z];last_t=-1
        until=np.full(3,-1,np.int64);counted=np.zeros(3,np.uint8)
        for i in range(len(bits)):
            k=period[i]
            if k<0 or (bits[i]&mask)!=mask or (side!=0 and directions[i]!=side):continue
            t=tickers[i]
            if t!=last_t:
                until[:]=-1;counted[:]=0;last_t=t
            if bars[i]<=until[k]:continue
            end=ends[i,ex]
            until[k]=end if end>=0 else 10**12
            if not closed[i,ex]:continue
            v=returns[i,ex]
            result[z,k,0]+=1
            if v>0:result[z,k,1]+=1;result[z,k,2]+=v
            elif v<0:result[z,k,3]-=v
            if not counted[k]:
                result[z,k,4]+=1;counted[k]=1
    return result
def metrics(a):
    n,win,pos,neg,tickers=a
    return dict(n=int(n),wins=int(win),win_pct=round(100*win/n,3) if n else None,
      mean_pct=round(100*(pos-neg)/n,5) if n else None,pf=round(pos/neg,4) if neg>0 else None,
      payoff=round((pos/win)/(neg/(n-win)),4) if win>0 and n>win and neg>0 else None,tickers=int(tickers))
def good(x,minn):
    return x["n"]>=minn and x["tickers"]>=5 and x["mean_pct"] is not None and x["mean_pct"]>0 and (x["pf"] or 0)>=1.2 and (x["payoff"] or 0)>=1.5
def evaluate(f,market):
    allflags=(*BASE_FLAGS,*p.MARKETS[market]);lookup={k:i for i,k in enumerate(allflags)}
    periods=p.CRYPTO_PERIODS if market=="Crypto" else p.PERIODS
    mins=(100,75,100) if market in ("US Stocks","US ETFs") else (50,30,50)
    candidates=menu(market);records=[]
    for (span,entry),g in f.groupby(["span","entry"]):
        g=g.sort_values(["ticker","bar"]).reset_index(drop=True)
        qs=[q for q in candidates if q[0]==span and q[1]==entry]
        if not qs:continue
        bit=np.zeros(len(g),dtype=np.uint64)
        for k,i in lookup.items():bit|=g[k].to_numpy(bool).astype(np.uint64)<<np.uint64(i)
        tick=pd.factorize(g.ticker,sort=False)[0].astype(np.int64)
        date=g.date.to_numpy(dtype="datetime64[ns]");per=np.full(len(g),-1,np.int64)
        ret=g[w.EXITS].to_numpy(float)-(COST-w.COST)
        ends=g[[k+"_end" for k in w.EXITS]].fillna(-1).to_numpy(np.int64)
        ed=g[[k+"_date" for k in w.EXITS]].to_numpy(dtype="datetime64[ns]")
        closed=np.zeros(ret.shape,bool)
        for k,(lo,hi) in enumerate(periods):
            si=(date>=np.datetime64(lo))&(date<np.datetime64(hi));per[si]=k
            closed[si]=np.isfinite(ret[si])&(ed[si]<np.datetime64(hi))
        req=np.array([sum(1<<lookup[k] for k in q[3]) for q in qs],np.uint64)
        sides=np.array([{"both":0,"LONG":1,"SHORT":-1}[q[2]] for q in qs],np.int8)
        directions=np.where(g.direction=="LONG",1,-1).astype(np.int8)
        ex=np.array([w.EXITS.index(q[4]) for q in qs],np.int64)
        a=exact(bit,tick,g.bar.to_numpy(np.int64),directions,per,ret,ends,closed,req,sides,ex)
        for q,z in zip(qs,a):
            aa,bb,cc=[metrics(x) for x in z]
            if cc["n"]<mins[2] or cc["tickers"]<5:continue
            records.append(dict(rule=p.rule(q),sources=sorted(candidates[q]),train=aa,validation=bb,test=cc,
               qualified=bool(good(aa,mins[0]) and good(bb,mins[1]) and good(cc,mins[2]))))
        print("CHAMPION_GROUP",market,span,entry,len(qs),len(records),flush=True)
    rank=lambda x:(x["test"]["win_pct"],x["test"]["n"],x["test"]["mean_pct"])
    positive=[x for x in records if x["test"]["mean_pct"]>0]
    qual=[x for x in records if x["qualified"]]
    # Historical-only ranking, intentionally explicit. No claim that selected leaders are out-of-sample.
    raw=max(records,key=rank) if records else None
    pos=max(positive,key=rank) if positive else None
    best=max(qual,key=rank) if qual else None
    safe=lambda x:"relative" not in x["rule"]["filters"] and "h4" not in x["rule"]["filters"]
    paper_qualified=max([x for x in qual if safe(x)],key=rank,default=None)
    paper_positive=max([x for x in positive if safe(x)],key=rank,default=None)
    # More conservative development-only leader among candidates meeting development constraints,
    # regardless of test; list only in the report to show difference.
    dev=[x for x in records if good(x["train"],mins[0]) and good(x["validation"],mins[1])]
    dev_best=max(dev,key=lambda x:(min(x["train"]["win_pct"],x["validation"]["win_pct"]),min(x["train"]["n"],x["validation"]["n"]))) if dev else None
    # Retain exact prior controls (even if too few test positions) on identical sample.
    ctl=p.CONTROLS.get(market,p.COMMON)
    controls=[p.detail(f,q,periods) for q in (p.COMMON,ctl)]
    top=sorted(qual,key=rank,reverse=True)[:5]
    return dict(market=market,events=len(f),tickers=int(f.ticker.nunique()),candidate_count=len(candidates),
        sampled_count=len(records),positive_count=len(positive),qualified_count=len(qual),minimum=mins,
        raw_leader=raw,positive_leader=pos,qualified_leader=best,developer_only_comparison=dev_best,paper_qualified=paper_qualified,paper_positive=paper_positive,
        controls=controls,top_qualified=top)
def main(market):
    f=load_data(market);r=evaluate(f,market)
    OUT.mkdir(exist_ok=True)
    (OUT/"report.json").write_text(json.dumps(r,indent=2,allow_nan=False,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)))
    print("CHAMPION_REPORT="+json.dumps(r,separators=(",",":"),allow_nan=False,default=lambda x:x.item() if isinstance(x,np.generic) else str(x)),flush=True)
if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("market",choices=p.MARKETS);main(a.parse_args().market)
