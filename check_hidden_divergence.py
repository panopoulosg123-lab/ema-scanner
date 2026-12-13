"""Small temporal and symmetry regression checks. Uses no market downloads."""
from hidden_divergence_research import *
def samples():
    rng=np.random.default_rng(202612)
    n=18000
    idx=pd.date_range(end=END,periods=n,freq='2h')
    c=100+np.cumsum(rng.normal(0,.15,n))
    f=pd.DataFrame(dict(Close=c,High=c+.1,Low=c-.1,Open=c,Volume=2),index=idx)
    def frame(freq,lab):
        return f.resample(freq,label=lab,closed='right').agg(dict(Open='first',High='max',Low='min',Close='last',Volume='sum'))
    return (frame('D','left'),frame('4h','right'),f)
def invert(f):
    return f.assign(Open=200-f.Open,High=200-f.Low,Low=200-f.High,Close=200-f.Close)
def test():
    d,f,u=samples()
    a=prepare(d,f,u,None)
    x=detect(a)
    y=detect(prepare(invert(d),invert(f),invert(u),None))
    assert x and any(q['hidden'] for q in x) and any(not q['hidden'] for q in x)
    assert [(q['bar'],q['hidden'],q['side']) for q in x]==[(q['bar'],q['hidden'],-q['side']) for q in y]
    for e in x[:8]:
        t=e['signaltime']
        b=prepare(d[d.index+TD(days=1)<=t],f.loc[:t],u.loc[:t],None)
        assert detect(b)==[r for r in x if r['signaltime']<=t]
    idx=pd.date_range('2026-01-01',periods=21,freq='4h')
    a=np.full((21,4),100.)
    for sign in (-1,1):
        a[:]=100.
        a[1,1]=104.;a[1,2]=96.
        assert fill(a,idx,0,sign,1)['reason']=='stop'
        a[1,:]=100.;a[2,0]=100-sign*5
        assert fill(a,idx,0,sign,1)['reason']=='gap_stop'
        assert fill(a,idx,1,sign,1)['status']=='incomplete'
        a[:]=100.
        assert fill(a,idx,0,sign,1)['net']==-.3
        a[2,1 if sign==1 else 2]=100+sign*3
        assert abs(fill(a,idx,0,sign,1)['net']-2.7)<1e-8
    print('SYMMETRY PREFIX EXITS PASS',len(x))
if __name__=='__main__':test()
