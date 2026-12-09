"""Second research pass: exhaustive original-filter subsets, ML, and cost stress."""
import itertools,json
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier,RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
import optimize_backtest as o

df=pd.read_csv("prior/data.csv",parse_dates=["date"])
for k in o.FLAGS:
    df[k]=df[k].map(lambda v:1. if str(v).lower() in ("true","1","1.0") else 0. if str(v).lower() in ("false","0","0.0") else np.nan)
df["direction"]=df.alert.str.split().str[0]
dates=df.date
splits=[(dates<"2023-10-01").to_numpy(),((dates>="2024-01-01")&(dates<"2025-10-01")).to_numpy(),(dates>="2026-01-01").to_numpy()]
# Use only known sample outcomes; new models fit training only.
names=list(o.EXITS);ret=df[names].to_numpy(float);valid=np.isfinite(ret);r=np.where(valid,ret,0);wins=(r>0)&valid
packed=np.concatenate([valid,wins,r,np.maximum(r,0),np.maximum(-r,0)],axis=1).astype(np.float32)
M=len(names);balanced=np.array([o.EXITS[k][0]!="bracket" or o.EXITS[k][2]>=o.EXITS[k][3] for k in names])
def stat(a,j):
    n,w,total,p,l=[float(a[j+M*k]) for k in range(5)]
    return dict(n=int(round(n)),wins=int(round(w)),win_pct=round(100*w/n,3) if n else None,mean_pct=round(100*total/n,5) if n else None,pf=round(p/l,4) if l>0 else None)
def direct(x):
    x=x[np.isfinite(x)];n=len(x);p=x[x>0].sum();l=-x[x<0].sum()
    return dict(n=n,wins=int((x>0).sum()),win_pct=round(100*(x>0).mean(),3) if n else None,mean_pct=round(100*x.mean(),5) if n else None,pf=round(p/l,4) if l>0 else None)
def rank(q):return (min(q["train"]["win_pct"],q["validation"]["win_pct"]),min(q["train"]["mean_pct"],q["validation"]["mean_pct"]),q["validation"]["n"])
gates={"all":np.ones(len(df),bool)}
for c in ["direction","market","regime","asset_regime"]:
    for v in df[c].dropna().unique():
        g=(df[c]==v).to_numpy();gates[c+"="+v]=g
        if c!="direction":
            for side in ["LONG","SHORT"]:gates[c+"="+v+"/"+side]=g&(df.direction==side).to_numpy()
core=o.OLD; flags=df[core].eq(1).to_numpy();masks={"none":np.ones(len(df),bool)}
for n in range(1,len(core)+1):
    for ks in itertools.combinations(range(len(core)),n):
        name=" & ".join(core[k] for k in ks)
        mask=flags[:,ks].all(axis=1)
        if (mask&splits[0]).sum()>=100 and (mask&splits[1]).sum()>=75:masks[name]=mask
print("CORE_MASKS",len(masks),flush=True)
rows=[];tested=0;target=0
def evaluate(label,mask,j,g,gate):
    global tested,target
    a,b,c=[direct(ret[mask&g&s,j]) for s in splits]
    if a["n"]<100 or b["n"]<75:return
    tested+=1
    if a["win_pct"]>=75 and b["win_pct"]>=75:target+=1
    if min(a["mean_pct"],b["mean_pct"])<=0 or min(a["pf"] or 0,b["pf"] or 0)<1.1:return
    rows.append(dict(gate=gate,filter=label,exit=names[j],balanced=bool(balanced[j]),train=a,validation=b,test=c))
keys=list(masks);mat=np.stack(list(masks.values())).astype(np.float32)
for gate,g in gates.items():
    idx=[np.flatnonzero(g&s) for s in splits]
    if len(idx[0])<100 or len(idx[1])<75:continue
    a=mat[:,idx[0]];b=mat[:,idx[1]]
    keep=np.flatnonzero((a.sum(1)>=100)&(b.sum(1)>=75))
    if not len(keep):continue
    aa=a[keep]@packed[idx[0]];bb=b[keep]@packed[idx[1]];cc=mat[keep][:,idx[2]]@packed[idx[2]]
    for k,i in enumerate(keep):
        for j in range(M):
            if aa[k,j]<100 or bb[k,j]<75:continue
            tested+=1;a1,b1=stat(aa[k],j),stat(bb[k],j)
            if a1["win_pct"]>=75 and b1["win_pct"]>=75:target+=1
            if min(a1["mean_pct"],b1["mean_pct"])<=0 or min(a1["pf"] or 0,b1["pf"] or 0)<1.1:continue
            rows.append(dict(gate=gate,filter=keys[i],exit=names[j],balanced=bool(balanced[j]),train=a1,validation=b1,test=stat(cc[k],j)))
    print("CORE_GATE",gate,tested,flush=True)
core_tested=tested
# Per-exit classification: regularized logistic, shallow boosted trees, shallow random forest.
categories=pd.get_dummies(df[["market","direction","regime","asset_regime"]],dtype=float)
x=pd.concat([df[o.FLAGS],df[o.FLAGS].isna().astype(float).add_suffix("_missing"),categories],axis=1).to_numpy(float)
model_exits=["fixed_5","fixed_10","fixed_20","fixed_60","tp1_sl1_20","tp2_sl2_20","tp2_sl2_60","trail_2_60","tp0.5_sl2_60"]
for exitname in model_exits:
    j=names.index(exitname);tr=splits[0]&valid[:,j];y=wins[tr,j]
    if y.sum()<30 or (~y).sum()<30:continue
    models={"logit":make_pipeline(SimpleImputer(strategy="constant",fill_value=0),LogisticRegression(C=.1,max_iter=500)),"boost":make_pipeline(SimpleImputer(strategy='constant',fill_value=0),GradientBoostingClassifier(n_estimators=60,max_depth=2,min_samples_leaf=80,learning_rate=.05,random_state=42)),"forest":make_pipeline(SimpleImputer(strategy="constant",fill_value=0),RandomForestClassifier(n_estimators=90,max_depth=4,min_samples_leaf=60,random_state=42,n_jobs=2))}
    for model,est in models.items():
        est.fit(x[tr],y);p=est.predict_proba(x)[:,1]
        for threshold in (.5,.525,.55,.575,.6,.625,.65,.675,.7,.725,.75):
            mask=p>=threshold
            for gate,g in gates.items():
                evaluate(f"{model}_{threshold}",mask,j,g,gate)
    print("ML_EXIT",exitname,tested,flush=True)
bal=sorted([q for q in rows if q["balanced"]],key=rank,reverse=True)
asym=sorted([q for q in rows if not q["balanced"]],key=rank,reverse=True)
robust=[q for q in bal if min(q["train"]["win_pct"],q["validation"]["win_pct"])>=75 and q["test"]["n"]>=50 and q["test"]["win_pct"]>=75 and q["test"]["mean_pct"]>0 and (q["test"]["pf"] or 0)>=1.1]
# Evaluate the fixed first-pass choice without changing thresholds or using 2026 to select.
prior=json.loads(Path("prior/report.json").read_text())
stress=[]
for q in (prior["best"],prior["asymmetric_best"]):
    mask=df[q["filter"].split(" & ")].eq(1).all(axis=1).to_numpy(copy=True)
    if q["gate"]!="all":mask &= (df.market==q["gate"]).to_numpy()
    j=names.index(q["exit"])
    stress.append(dict(filter=q["filter"],exit=q["exit"],costs={str(cost):{label:direct(ret[mask&s,j]-(cost-.002)) for label,s in zip(("train","validation","test"),splits)} for cost in (.002,.003,.004,.006)},quarter_2026={str(k):direct(ret[mask&splits[2]&(dates.dt.to_period("Q")==k).to_numpy(),j]) for k in dates[splits[2]].dt.to_period("Q").unique()}))
report=dict(signals=len(df),all_core_subsets=2**len(core),core_masks_with_sample=len(masks),core_tested=core_tested,ml_tested=tested-core_tested,total_tested=tested,qualified_balanced=len(bal),qualified_asymmetric=len(asym),robust_75_count=len(robust),best=bal[0] if bal else None,best_asymmetric=asym[0] if asym else None,top_balanced=bal[:5],top_asymmetric=asym[:5],stress=stress)
Path("stress_results").mkdir(exist_ok=True)
Path("stress_results/report.json").write_text(json.dumps(report,indent=2,allow_nan=False))
pd.DataFrame(rows).to_csv("stress_results/candidates.csv",index=False)
print("STRESS_REPORT="+json.dumps(report,separators=(",",":"),allow_nan=False),flush=True)
