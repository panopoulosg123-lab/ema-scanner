"""Symmetric replay, delayed entry, prefix, signal and invalidation tests."""
import numpy as np
import pandas as pd
import h2_warning_study as r
from check_hidden_divergence import samples,invert
def check():
    d,f,u=samples()
    a=r.hd.prepare(d,f,u,None)
    a2=r.hd.prepare(invert(d),invert(f),invert(u),None)
    signs=r.hooks(r.hd.averages(f));null=np.zeros_like(signs)
    xx=r.hd.detect(a);yy=r.hd.detect(a2)
    assert len(xx)==len(yy)>0
    for x,y in zip(xx,yy):
        k=x['bar']
        p=r.entries(a,x,k,null,signs)
        assert p==r.entries(a2,y,k,null,-signs)
        assert p.get('center')==r.hd.confirmation(a,x)
        assert r.later_warning(a,x)==r.later_warning(a2,y)
        assert p['now']==k and all(k<v<=k+20 for key,v in p.items() if key!='now')
        for at in [k+1,k+7,k+15]:
            mini={n:(v[:at] if n in ('idx','c','low','high','h','fast','mid','slow') else v) for n,v in a.items()}
            assert r.entries(mini,x,k,null[:at],signs[:at])=={key:v for key,v in p.items() if v<at}
    c=np.arange(100.,140.)
    a=dict(idx=pd.date_range('2026-01-02',freq='4h',periods=len(c)),wt=pd.date_range('2026-01-01',periods=1),
           w=[1],high=c+.2,low=c-.2,c=c,fast=c-1,mid=c-2,slow=c-3,h=c-112)
    e=dict(side=1,bar=10,p1=103,breakout=114)
    ell=np.zeros(len(c));ell[12]=1;hk=np.zeros(len(c));hk[11]=-1;hk[13]=1
    assert r.entries(a,e,10,ell,hk)==dict(now=10,price=11,ema=11,center=15,elliott=12,hook=13,scanner=12,joint=12)
    a['low'][11]=103
    assert r.entries(a,e,10,ell,hk)==dict(now=10)
    print('PASS H2 WAIT SYMMETRY PREFIX AND INVALIDATION',len(xx))
if __name__=='__main__':check()
