"""Exit-only replay. Pick on the original 65 by mean net R, NOT win rate;
evaluate unchanged on the 70 and fresh, disjoint ticker samples. Same period.
"""
from pathlib import Path
from itertools import product
import numpy as np
import pandas as pd
COST=.30
# One target cannot trigger breakeven before it exits. Skip duplicates.
GRID=[(a,b,c,h) for a,b,c,h in product([1.,1.5,2.],[1.,1.5,2.,3.,0.],[False,True],['fixed','macd','ema21']) if not (b==1. and c)]
BASE=(1.5,2.,False,'fixed')
def code(strategy):
    a,b,c,h=strategy
    return f'A{a:g}_T{b:g}_B{int(c)}_{h}'

def simulate(path,s,atr,params):
    mult,reward,arm,signal=params
    # Path = [op, favorable extreme, adverse extreme, cl, hist, cl-ema21],
    # in percentage points signed for direction, zero at next-bar open.
    risk=mult*atr
    assert risk>0 and s in (-1,1)
    stop=-risk;target=risk*reward if reward else np.inf
    unreachable=bool(s<0 and reward and target>=100)
    if unreachable:target=np.inf
    pending=False;raised=False;both=False
    for k in range(1,21):
        op,good,bad,cl,hist,dist=path[k]
        # Active bracket at the open wins priority. A queued indicator exit
        # fills at that same open, before checking the bar's high or low.
        if op<=stop:
            px=op;reason='gap_be' if raised else 'gap_stop';break
        if op>=target:
            px=target;reason='gap_target';break
        if pending:
            px=op;reason=signal;break
        if bad<=stop:
            both=good>=target;px=stop;reason='be' if raised else 'stop';break
        if good>=target:
            px=target;reason='target';break
        if k==20:px=cl;reason='timeout';break
        # Never backdate a stop change to the candle touching +1R.
        if arm and good>=risk:stop=0.;raised=True
        if signal=='macd':pending=path[k-1,4]>=0 and hist<0
        if signal=='ema21':pending=path[k-1,5]>=0 and dist<0
    return dict(held=k,reason=reason,raised=raised,ambiguous=both,unreachable=unreachable,
                gross=px,net=px-COST,risk=risk,net_r=(px-COST)/risk)

def orient(g,s):
    z=g[['op','hi','lo','cl','hist','ema21']].to_numpy(float)*s
    if s==-1:z[:,[1,2]]=z[:,[2,1]]
    z[:,5]=z[:,3]-z[:,5]
    return z

def load(folder):
    def get(stem):
        return pd.concat([pd.read_csv(Path(folder)/f'{stem}_{i}.csv.gz',na_values=[''],keep_default_na=False) for i in range(12)],ignore_index=True)
    return get('cov'),get('paths')

def replay(paths):
    rows=[]
    for (t,tm),g in paths.groupby(['ticker','decision'],sort=True):
        g=g.sort_values('bar');v=g.iloc[0];s=int(v.side)
        assert np.array_equal(g.bar,np.arange(21)) and g.stamp.is_monotonic_increasing and g.stamp.is_unique
        path=orient(g,s)
        assert np.isfinite(path).all() and abs(path[1,0])<1e-7
        assert np.all(path[:,1]>=path[:,2]) and np.all(path[1:,1]>=path[1:,0]-1e-6) and np.all(path[1:,2]<=path[1:,0]+1e-6)
        for args in GRID:
            result=simulate(path,s,v.atr_pct,args)
            rows.append(dict(ticker=t,sample=v['sample'],market=v.market,side=s,decision=tm,
                      arm=code(args),stop_atr=args[0],target_r=args[1],breakeven=args[2],signal=args[3],
                      exit_bar_close=g.stamp.iloc[result['held']],**result))
    return pd.DataFrame(rows)

def pick(g):
    rank=g[g['sample']=='original'].groupby('arm').net_r.mean().sort_values(ascending=False,kind='stable')
    return rank.index[0]

def check():
    assert len(GRID)==len(set(map(code,GRID)))==81
    p=np.zeros((21,6));p[:,4:]=1
    assert simulate(p,1,1,BASE)['net']==-.3
    x=p.copy();x[1,1:3]=[4,-2]
    r=simulate(x,1,1,BASE);assert r['ambiguous'] and r['reason']=='stop'
    x=p.copy();x[1,1:3]=[1.6,-.2];x[2,0]=-.7
    r=simulate(x,1,1,(1.5,2,True,'fixed'));assert r['reason']=='gap_be' and r['held']==2 and r['net']==-1
    x[2,0]=.5
    assert simulate(x,1,1,(1.5,2,True,'fixed'))['reason']=='be'
    x=p.copy();x[1,4:]=-1;x[2,0]=.5;x[2,2]=-2
    for key in ['macd','ema21']:
        r=simulate(x,1,1,(1.5,0,False,key));assert r['held']==2 and r['reason']==key and r['net']==.2
    x=p.copy();x[-1,4:]=-1
    assert simulate(x,1,1,(1.5,0,False,'macd'))['reason']=='timeout'
    x=p.copy();x[1,0]=-4
    assert simulate(x,1,1,BASE)['net']==-4.3
    x=p.copy();x[1,0]=5
    assert simulate(x,1,1,BASE)['net']==2.7
    assert simulate(p,-1,23,(2.,3.,False,'fixed'))['unreachable']
    print('PASS 81 exit rules, timing, gaps, ambiguous bars, target bounds')
if __name__=='__main__':
    import sys
    check()
    if len(sys.argv)>1:
        cov,paths=load(sys.argv[1]);res=replay(paths)
        assert cov.ticker.is_unique and len(res)==cov.trades.sum()*len(GRID)
        leader=pick(res)
        print('TOP_ORIGINAL_R',leader)
        print(res[res.arm.isin([code(BASE),leader])].groupby(['sample','arm']).net.agg(['count','mean']))
        res.to_csv(Path(sys.argv[1])/'outcomes.csv.gz',index=False,float_format='%.13g')
