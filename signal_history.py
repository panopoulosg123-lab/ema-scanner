"""Forward signal observations, never orders. Only samples recorded by v3 can mature.
Fixed-horizon and market/strategy-specific exits are scored separately.
"""
import json
from pathlib import Path
import math
from strategy_settings import enabled
import pandas as pd
from wave3_research import averages

FEE=.30
def timestamp(x):
    t=pd.Timestamp(x)
    return t.tz_convert('UTC').tz_localize(None) if t.tzinfo else t

def read(path):
    if not Path(path).exists():return {}
    return json.loads(Path(path).read_text()).get('observations',{})

def settle(row,f,d,i,kind):
    """Simulated returns in percentage points; the entry is the next open."""
    s=1 if row['side']=='LONG' else -1
    entry=float(f.Open.iloc[i+1])
    if not math.isfinite(entry) or entry<=0:return None
    if kind=='elliott':
        stop=float(row['stop']);risk=s*(entry-stop)
        goal=row['target'];limit=row['bars']
        if not .003<=risk/entry<=.20 or stop<=0 or entry+s*goal*risk<=0:return 'invalid'
    else:
        risk=(1.5 if kind=='hook' else 2.)*float(d.atr.iloc[i])
        goal=2. if kind=='hook' else 3.
        stop=entry-s*risk;limit=20
        if not math.isfinite(risk) or risk<=0 or stop<=0:return 'invalid'
    target=entry+s*goal*risk
    if target<=0 and kind=='hook':return 'invalid'
    pending=False
    for j in range(i+1,min(len(f),i+limit+1)):
        op,hi,lo,cl=(float(f[col].iloc[j]) for col in ('Open','High','Low','Close'))
        if s*(op-stop)<=0:px=op
        elif target>0 and s*(op-target)>=0 and kind!='elliott':px=target
        elif pending:px=op
        elif s*((lo if s==1 else hi)-stop)<=0:px=stop
        elif target>0 and s*((hi if s==1 else lo)-target)>=0:px=target
        elif j==i+limit:px=cl
        else:
            if kind not in ('elliott','hook'):
                pending=(s*(f.Close.iloc[j-1]-d.e21.iloc[j-1])>=0 and s*(cl-d.e21.iloc[j])<0)
            continue
        return round(float(100*s*(px/entry-1)-FEE),6)
    return None

def resolve(history,ticker,frame,tf,now):
    # Return only newly measured fields. The merge retains unmatched pending observations.
    result={}
    frames={tf:frame};indicators={}
    for key,r in history.get(ticker,{}).items():
        if r.get('fixed') is not None and len(r.get('results',{}))==len(r['kinds']):continue
        interval=r['tf']
        if interval=='1W' and tf=='1D' and interval not in frames:
            w=frame.resample('W-SUN').agg(dict(Open='first',High='max',Low='min',Close='last')).dropna()
            frames[interval]=w[w.index<timestamp(now).normalize()]
        if interval not in frames:continue
        f=frames[interval];stamp=timestamp(r['date'])
        if stamp not in f.index:continue
        i=f.index.get_loc(stamp)
        if i+1>=len(f):continue
        if interval not in indicators:indicators[interval]=averages(f)
        row=dict(r,results=dict(r.get('results',{})))
        if i+20<len(f) and 'fixed' not in row:
            s=1 if r['side']=='LONG' else -1
            row['fixed']=round(float(100*s*(f.Close.iloc[i+20]/f.Open.iloc[i+1]-1)-FEE),6)
        for k in r['kinds']:
            if k not in row['results']:
                value=settle(r,f,indicators[interval],i,k)
                if value is not None:row['results'][k]=value
        if row!=r:result[key]=row
    return result

def groups(snapshot):
    """Match only at the identical symbol, side, timeframe and completed bar."""
    groups={}
    def add(r,kind):
        key=(r['Ticker'],r['Timeframe'],str(timestamp(r['Date'])),r['Direction'])
        groups.setdefault(key,{})[kind]=r
    for r in snapshot['rows']:
        q=r.get('Signal')
        if q:add(dict(Ticker=r['Ticker'],Market=r['Market'],Timeframe=snapshot['timeframe'],
                      Date=q['date'],Direction=q['direction'],Close=q.get('close',r.get('Price')),signal=q),'elliott')
    for r in snapshot.get('opportunities',[]):add(r,'hook')
    for r in snapshot.get('indications',[]):add(r,r['Strategy'])
    return groups

def update(snapshot,old,parts):
    history=old.get('observations',{})
    for p in parts:
        for ticker,settled in p.get('settled',{}).items():
            if settled:history.setdefault(ticker,{}).update(settled)
    current=timestamp(snapshot['updated_at'])
    combos=[]
    for (t,tf,dt,side),group in groups(snapshot).items():
        age=current-timestamp(dt)
        if tf=='1W' and (current.normalize()-timestamp(dt)).days!=1:continue
        if tf=='H4' and not pd.Timedelta(0)<=age<=pd.Timedelta(hours=6):continue
        sig=group.get('elliott',{}).get('signal',{})
        row=dict(tf=tf,date=dt,side=side,market=next(iter(group.values()))['Market'],
                 kinds=sorted(group),results={})
        if sig:row.update(stop=sig['stop'],target=sig['target_r'],bars=sig['holding_bars'])
        key='|'.join([tf,dt,side])
        book=history.setdefault(t,{})
        if key in book:
            saved=book[key]
            row['kinds']=sorted(set(row['kinds']+saved['kinds']))
            book[key]={**row,**saved,'kinds':row['kinds']}
        else:book[key]=row
        if enabled('combinations') and len(group)>=2:combos.append(dict(Ticker=t,Timeframe=tf,Direction=side,Date=dt,Strategies=' + '.join(sorted(group))))
    snapshot['combinations']=combos
    snapshot['observations']=history
    metrics={}
    for book in history.values():
        for r in book.values():
            kinds=r['kinds']
            for k in kinds+(['+'.join(kinds)] if len(kinds)>1 else []):
                key=(r['market'],r['tf'],r['side'],k)
                g=metrics.setdefault(key,dict(Market=key[0],Timeframe=key[1],Direction=key[2],Strategy=k,
                         total=0,closed=0,wins=0,net=0.,invalid=0))
                g['total']+=1
                val=r.get('fixed') if '+' in k else r['results'].get(k)
                if val=='invalid':g['invalid']+=1
                elif val is not None:
                    g['closed']+=1;g['wins']+=int(val>0);g['net']+=val
    for g in metrics.values():
        n=g['closed'];g['pending']=g['total']-n-g['invalid']
        g['win_pct']=round(100*g['wins']/n,2) if n else None
        total=g.pop('net');g['mean_pct']=round(total/n,4) if n else None
    snapshot['forward_stats']=list(metrics.values())
