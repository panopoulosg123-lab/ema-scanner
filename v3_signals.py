"""Close-only v3 observations. Detection is independent of Elliott, Hooks and execution."""
import numpy as np
import pandas as pd
from wave3_research import averages
from wave1_macd_research import macd_pivots
from opportunity_hook import latest as latest_hook

WINDOW=20
LABELS={
    'classic':'Κλασική απόκλιση MACD',
    'hidden':'🟡 Κρυφή απόκλιση',
    'fractal':'🟢 Συγχρονισμός MACD 1W/1D/H4/H2',
    'swing':'🔵 Διάσπαση επιπέδου MACD',
    'ema3':'◆ Επιβεβαίωση 3 κεριών + EMA 8/21 + SMA50',
    'elliott':'Elliott','hook':'MACD Hook',
}
def side(s):return 'LONG' if s==1 else 'SHORT'

def daily_classic(f, ticker, market, today):
    """Only yesterday's close can confirm a new 1D divergence. Dates are UTC."""
    cutoff = pd.Timestamp(today).normalize()
    f = f.loc[f.index < cutoff]
    if f.empty or f.index[-1] != cutoff - pd.Timedelta(days=1):
        return None
    points = macd_pivots(f)
    last = len(f) - 1
    if last not in points:
        return None

    # macd_pivots keys are confirmation bars. Sample MACD at the actual
    # High/Low of each completed phase, never on its confirmation bar.
    kind, k, price = points[last]
    previous = next((p for i, p in reversed(points.items())
                     if i < last and p[0] == kind), None)
    if previous is None:
        return None
    _, j, prior = previous
    # +1 high: higher price, lower MACD. -1 low: lower price, higher MACD.
    # Always compare consecutive like pivots, regardless of the zero line.
    if kind * (price - prior) <= 0:
        return None
    macd = averages(f).macd
    m1, m2 = float(macd.iloc[j]), float(macd.iloc[k])
    close = float(f.Close.iloc[last])
    if not np.isfinite([prior, price, m1, m2, close]).all() or min(prior, price, close) <= 0:
        return None
    if kind * (m2 - m1) >= 0:
        return None
    return dict(Strategy='classic', Ticker=ticker, Market=market, Timeframe='1D',
                Direction=side(-kind), Date=str(f.index[last].date()), Close=close,
                PriorDate=str(f.index[j].date()), PivotDate=str(f.index[k].date()),
                Prior=float(prior), Pivot=float(price), MACD1=m1, MACD2=m2)

def price_break(closes,points,s):
    # A level becomes available strictly on its confirmation bar. Fire once
    # for the first closing break, not on every close above the same level.
    for i,(kind,_,level) in reversed(list(points.items())):
        if kind!=s:continue
        if s*(closes[-1]-level)>0 and np.all(s*(closes[max(0,i-1):-1]-level)<=0):
            return float(level)
        return None

def swings(f,g,points):
    """Eligible H4 phase ends in the trailing window; confirmation, not pivot, is signal time."""
    idx=f.index;h=g.macd.to_numpy();prior={}
    for i,(kind,k,level) in points.items():
        s=-kind
        if not np.isfinite(h[k]) or s*h[k]>=0:continue
        old=prior.get(s)
        prior[s]=(k,level,h[k])
        if i<max(100,len(f)-1-WINDOW) or old is None:continue
        j,p,m=old
        if s*(level-p)<=0:continue
        if s*((f.Low if s>0 else f.High).iloc[i]-level)<0:continue
        yield dict(i=i,k=k,s=s,hidden=bool(s*(h[k]-m)<0),pivot=level,old=p,
                   old_macd=m,new_macd=h[k],when=idx[i])

def daily_leg(a,j,s):
    if j<100 or not s*a['dm'][j]<0:return None
    keys=a['keys'];q=np.searchsorted(keys,j,side='right')-1
    if q<1:return None
    if a['p'][keys[q]][0]!=s:q-=1
    if q<1:return None
    k=keys[q]
    if s*a['dm'][k-1]<=0:return None
    prior=a['p'][keys[q-1]][2]
    cur=a['dl'][k:j+1].min() if s==1 else a['dh'][k:j+1].max()
    return k if s*(cur-prior)>0 else None

def clock(d,sessions):
    ends={b.tz_localize(None).normalize():b.tz_localize(None) for _,b in (sessions or [])}
    return pd.DatetimeIndex([ends.get(z,z+pd.Timedelta(days=1)) for z in d.index])

def context(d,two,sessions,now):
    # No unfinished daily/weekly bars (even at the first bar of a new week).
    d=d.loc[clock(d,sessions)<=now]
    two=two.loc[two.index<=now]
    w=d.resample('W-SUN').agg(dict(Open='first',High='max',Low='min',Close='last')).dropna()
    wt=w.index+pd.Timedelta(days=1);w=w.loc[wt<=now]
    if len(w)<60 or len(d)<101 or len(two)<101:raise ValueError('short multi-timeframe history')
    p=macd_pivots(d);z=averages(two)
    return dict(dt=clock(d,sessions),wt=w.index+pd.Timedelta(days=1),it=two.index,
                dm=averages(d).macd.to_numpy(),dl=d.Low.to_numpy(),dh=d.High.to_numpy(),
                wm=averages(w).macd.to_numpy(),im=z.macd.to_numpy(),h2_hook=latest_hook(z),
                keys=np.array(list(p),dtype=int),p=p)

def aligned(a,tm,s):
    w=a['wt'].searchsorted(tm,'right')-1
    d=a['dt'].searchsorted(tm,'right')-1
    k=a['it'].searchsorted(tm,'right')-1
    if w<59 or d<100 or k<100:return False
    if tm-a['wt'][w]>pd.Timedelta(days=12) or tm-a['dt'][d]>pd.Timedelta(days=6):return False
    if tm-a['it'][k]>pd.Timedelta(hours=4):return False
    return bool(s*a['wm'][w]>0 and s*a['dm'][d]<0 and s*a['im'][k]>0)

def follow(f,g,e,a):
    # Independent synchronization may occur later. The previously researched
    # EMA route requires the full hidden + H2 setup already at the first cross.
    i,s=e['i'],e['s'];t=f.index
    if s*g.macd.iloc[i]>=0:return []
    j=a['dt'].searchsorted(t[i],'right')-1
    k=daily_leg(a,j,s)
    if k is None or t[e['k']]<=a['dt'][k-1]:return []
    first=None;ema=None
    for b in range(i,len(f)):
        w=a['wt'].searchsorted(t[b],'right')-1
        if w<59 or s*a['wm'][w]<=0:return []
        if b>i and s*((f.Low if s>0 else f.High).iloc[b]-e['pivot'])<=0:return []
        if first is None and s*g['hist'].iloc[b]>0 and aligned(a,t[b],s):
            first=b
        if b>i and e['hidden'] and first==i and ema is None:
            c=f.Close.iloc[b]
            level=f.High.iloc[b-3:b].max() if s>0 else f.Low.iloc[b-3:b].min()
            vals=[c,g.e8.iloc[b],g.e21.iloc[b],g.e50.iloc[b]]
            if s*(c-level)>0 and all(s*(x-y)>0 for x,y in zip(vals,vals[1:])):
                ema=b
    result=[]
    if first==len(f)-1:result.append('fractal')
    if ema==len(f)-1:result.append('ema3')
    return result

def detect(f,ticker,market,get_context):
    """Run H4-only detectors even if the second data source fails."""
    rows={};err=None
    if len(f)<101:return [],'short H4'
    g=averages(f);points=macd_pivots(f);now=f.index[-1];cl=f.Close.to_numpy()
    def emit(key,s,**meta):
        rows[key,s]=dict(Strategy=key,Ticker=ticker,Market=market,Direction=side(s),
                         Timeframe='H4',Date=str(now),Close=float(cl[-1]),**meta)
    for s in (1,-1):
        level=price_break(cl,points,s)
        if level is not None:emit('swing',s,Level=level)
    events=list(swings(f,g,points))
    for e in events:
        if e['hidden'] and e['i']==len(f)-1:
            emit('hidden',e['s'],Prior=float(e['old']),Pivot=float(e['pivot']),
                 MACD1=float(e['old_macd']),MACD2=float(e['new_macd']))
    needed=[e for e in events if e['s']*g.macd.iloc[e['i']]<0]
    if needed:
        try:
            a=get_context()
            if now-a['it'][-1]>pd.Timedelta(hours=4) or now-a['dt'][-1]>pd.Timedelta(days=6):
                raise ValueError('stale context')
            for e in needed:
                for key in follow(f,g,e,a):
                    emit(key,e['s'],Origin=str(e['when']),Pivot=float(e['pivot']),
                         H2Hook=bool(a['h2_hook']==side(e['s'])))
        except Exception as exc:
            err=type(exc).__name__+': '+str(exc)[:65]
    return list(rows.values()),err
