"""Official H4 extension. Same frozen market rules, separately measured intraday bars."""
import argparse,json,math,os
from pathlib import Path
from datetime import date, timedelta
from dateutil.easter import easter, EASTER_ORTHODOX
import numpy as np
import historical_rules
import pandas as pd
import yfinance as yf
import exchange_calendars as xc
import official_scanner as daily
import wave3_champion_paper as base
import champion_macd_addon as addon
import champion_macd_paper as paper
import wave3_research as w
from strategy_settings import enabled, champion, SETTINGS
from setup_breakouts import breakouts
from extra_signals import h4_extensions
from daily_squeeze import scan_squeeze_h4
from opportunity_hook import opportunities
import signal_history as tracking
import system_scan
import v3_signals as multi
VERSION=daily.VERSION
CONFIG=daily.CONFIG
UNIVERSE=daily.UNIVERSE
SNAP=Path('data/latest_h4.json')
PLAN=Path('h4_plan.json')
COLS=['Open','High','Low','Close','Volume']
EQUITY={'US Stocks':'XNYS','US ETFs':'XNYS','Greek Stocks':'XATH'}
HOUR=pd.Timedelta(hours=1)
FOUR=pd.Timedelta(hours=4)

def now_utc():return pd.Timestamp.now(tz='UTC')
def ts(x):
    q=pd.Timestamp(x)
    return q.tz_localize('UTC') if q.tzinfo is None else q.tz_convert('UTC')

def schedule(market,now,days=730):
    if market=='Greek Stocks':
        # ATHEX does not exist in exchange_calendars. Main market regular session:
        # https://athens.euronext.com/en/trade/trading-model/calendar
        # Opening tolerance from 10:00 accommodates provider hourly anchoring.
        # The exchange's 2026 calendar includes Western/Orthodox Easter.
        years=range((now-pd.Timedelta(days=days)).year,now.year+1)
        holidays=set()
        for y in years:
            holidays.update(date(y,m,d) for m,d in [(1,1),(1,6),(3,25),(5,1),(8,15),(10,28),(12,24),(12,25),(12,26)])
            east=easter(y,EASTER_ORTHODOX);west=easter(y)
            holidays.update(east+timedelta(days=k) for k in (-48,-2,1,50))
            holidays.update(west+timedelta(days=k) for k in (-2,1))
            if y==2027:holidays.add(date(y,12,31))
        result=[]
        for d in pd.date_range((now-pd.Timedelta(days=days)).date(),now.date(),freq='B'):
            if d.date() in holidays:continue
            a=(d+pd.Timedelta(hours=10)).tz_localize('Europe/Athens').tz_convert('UTC')
            b=(d+pd.Timedelta(hours=17,minutes=20)).tz_localize('Europe/Athens').tz_convert('UTC')
            result.append((a,b))
        return result
    cal=xc.get_calendar(EQUITY[market])
    s=cal.schedule.loc[(now-pd.Timedelta(days=days)).date().isoformat():now.date().isoformat()]
    return [(ts(a),ts(b)) for a,b in zip(s['open'],s['close'])]

def expected_end(market,now):
    if market in EQUITY:
        delay=pd.Timedelta(minutes=30) if market=='Greek Stocks' else pd.Timedelta(0)
        ends=[e for a,b in schedule(market,now,14) for e in (min(a+FOUR+delay,b),b) if e<=now]
        if not ends:raise ValueError('no completed market session')
        return max(ends)
    return now.floor('4h')

def clean(f):
    if isinstance(f.columns,pd.MultiIndex):f.columns=f.columns.get_level_values(0)
    if f.empty:raise ValueError('empty hourly data')
    f=f[COLS].copy().sort_index();f=f.loc[~f.index.duplicated(keep='last')]
    if f.index.tz is None:raise ValueError('hourly timestamps lack timezone')
    f.index=f.index.tz_convert('UTC').astype('datetime64[ns, UTC]')
    f=f.dropna(subset=COLS[:4])
    f=f.loc[np.isfinite(f[COLS[:4]]).all(axis=1)&(f[COLS[:4]]>0).all(axis=1)&(f.High>=f.Low)]
    f.Volume=f.Volume.fillna(0)
    return f

def aggregate(f,market,now,sessions=None,hours=4):
    """Labels are close timestamps UTC. Stocks use session-anchored bars, including the final shorter exchange candle."""
    if hours not in (2,4):raise ValueError("unsupported intraday bar")
    duration=pd.Timedelta(hours=hours)
    f=clean(f);now=ts(now)
    if market in EQUITY:
        sessions=schedule(market,now) if sessions is None else sessions
        opens=np.array([a.value for a,b in sessions]);closes=np.array([b.value for a,b in sessions])
        pos=np.searchsorted(opens,f.index.asi8,side='right')-1
        valid=(pos>=0)
        pos=np.maximum(pos,0);valid&=f.index.asi8<closes[pos]
        f=f.iloc[np.flatnonzero(valid)].copy();pos=pos[valid]
        if not len(f):raise ValueError('no hourly rows during sessions')
        a=pd.DataFrame({'session':pos,'time':f.index.asi8})
        first=a.groupby('session').time.transform('min').to_numpy()
        # Provider session-open anchoring may differ from auction schedule by <=30 min.
        valid=(first-opens[pos]>=0)&(first-opens[pos]<=pd.Timedelta(minutes=30).value)
        valid&=(f.index.asi8-first)%HOUR.value==0
        f=f.iloc[np.flatnonzero(valid)].copy();pos=pos[valid];first=first[valid]
        if not len(f):raise ValueError('no aligned regular-session hours')
        start=first+((f.index.asi8-first)//duration.value)*duration.value
        end=np.minimum(start+duration.value,closes[pos])
    else:
        start=f.index.floor(f'{hours}h').asi8;end=start+duration.value
    frame=f.assign(bucket=pd.to_datetime(end,utc=True),start=start,stamp=f.index.asi8)
    frame=frame[frame.bucket<=now-pd.Timedelta(minutes=5)]
    if frame.empty:raise ValueError('no completed H4 windows')
    grouped=frame.groupby('bucket',sort=True);out=grouped.agg(
        Open=('Open','first'),High=('High','max'),Low=('Low','min'),Close=('Close','last'),Volume=('Volume','sum'),
        hours=('stamp','size'),lo=('stamp','min'),hi=('stamp','max'),start=('start','first'))
    expected=np.ceil((out.index.asi8-out.start.to_numpy())/HOUR.value).astype(int)
    consecutive=(out.hi-out.lo)==(out.hours-1)*HOUR.value
    if market in EQUITY or market=='Crypto':
        ok=(out.hours==expected)&(out.lo==out.start)&consecutive
    else:
        # FX/futures can have maintenance breaks and short opening/closing buckets.
        # Retain only contiguous observed hours, never unfinished UTC buckets.
        ok=(out.hours>=1)&(out.hours<=hours)&consecutive
    out=out.loc[ok,COLS+['hours']].copy()
    out.index=out.index.tz_localize(None)
    return out

def download(t,market,now,sessions=None,include_raw=False):
    for attempt in range(2):
        try:
            f=yf.download(t,start=(now-pd.Timedelta(days=720)).to_pydatetime(),end=now.to_pydatetime(),
                          interval='1h',auto_adjust=True,progress=False,threads=False,timeout=25,prepost=False)
            bars=aggregate(f,market,now,sessions)
            return (bars,f) if include_raw else bars
        except Exception:
            if attempt:raise

def compute(f,t,market,refs):
    records=[]; signal=None
    for policy in daily.policies(market):
        if not champion(market,policy["rule"]["side"]):continue
        trades,latest=compute_one(f,t,market,refs,policy)
        records.extend(trades)
        if latest:
            if signal:raise ValueError('conflicting Elliott geometry')
            signal=latest
    return records,signal

def compute_one(f,t,market,refs,policy):
    rule=policy['rule']
    g=base.candidate_signals(f,t,market,rule,refs).reset_index(drop=True)
    if g.empty:return [],None
    feat=pd.DataFrame(addon.indicators(f,g))
    if len(feat)!=len(g):raise ValueError('unmatched MACD geometry')
    g=g.join(feat.set_index('idx'))
    trades=paper.simulate(f,g[g[policy['gate']]],rule)
    signal=None
    for r in reversed(trades):
        if r['status']!='pending_entry' or pd.Timestamp(r['signal_date'])!=f.index[-1]:continue
        price=float(f.Close.iloc[-1]);sgn=1 if r['direction']=='LONG' else -1
        if not np.isfinite(price) or r['stop']<=0:raise ValueError('invalid stop')
        signal={'direction':r['direction'],'date':ts(r['signal_date']).isoformat(),
            'wave0':float(r['wave0']),'wave1':float(r['wave1']),'wave2':float(r['wave2']),'stop':float(r['stop']),
            'close':price,'indicative_risk_pct':100*sgn*(price-r['stop'])/price,
            'target_r':float(rule['exit'].split('_')[0][1:]),'holding_bars':int(rule['exit'].split('_')[1]),
            'additional':policy is daily.OPPOSITE[market], 'gate':policy['gate'],'entry_rule':rule['entry'],'filters':rule['filters'],'status':'pending_next_open'}
        break
    return trades,signal

def plan(force):
    u=json.loads(UNIVERSE.read_text());now=now_utc()
    old=json.loads(SNAP.read_text()) if SNAP.exists() else {}
    marks=old.get('market_watermarks',{}) if old.get('version')==VERSION else {}
    due={}
    for market in CONFIG['markets']:
        if not force and market in ('Forex','Commodities') and (now.dayofweek==5 and now.hour>=4 or now.dayofweek==6 and now.hour<20):continue
        end=expected_end(market,now)
        if force or market not in marks or ts(marks[market])<end:due[market]=end.isoformat()
    items=[x for x in u if x['market'] in due]
    count=min(18,max(1,math.ceil(len(items)/95)))
    obj={'now':now.isoformat(),'markets':due,'items':items,'count':count,'force':force}
    PLAN.write_text(json.dumps(obj,ensure_ascii=False));print('H4_PLAN',len(items),due,count,flush=True)
    out=os.getenv('GITHUB_OUTPUT')
    if out:
        with open(out,'a') as f:f.write(f"active={'true' if items else 'false'}\ncount={count}\nmatrix={json.dumps(list(range(count)))}\n")

def stats(trades):
    x=[float(r['net_pct']) for r in trades if r['status']=='closed' and np.isfinite(r['net_pct'])]
    return dict(n=len(x),wins=sum(v>0 for v in x),sum_net=float(sum(x)),gross_win=float(sum(v for v in x if v>0)),gross_loss=float(-sum(v for v in x if v<0)))

def scan(index):
    obj=json.loads(PLAN.read_text());now=ts(obj['now']);items=obj['items'][index::obj['count']]
    sessions={m:schedule(m,now) for m in set(x['market'] for x in items) if m in EQUITY}
    refs={}
    if 'Greek Stocks' in sessions:
        for t,m in [('^ATG','Greek Stocks'),('GREK','US ETFs')]:
            try:
                a=download(t,m,now,sessions.get(m))
                if len(a)>=250:refs['greek']=a.Close;break
            except Exception:pass
    profiles=[];legacy_hits=[];legacy_errors=[];setup_hits=[];extra=[];extra_errors=[]
    squeezes=[]
    hooks=[];rows=[];errors=[];metrics={}
    indications=[];context_errors=[];settled={};book=tracking.read(SNAP)
    checked=0;contexts=0
    system={};system_errors=[]
    for j,item in enumerate(items,1):
        t,m=item['ticker'],item['market']
        try:
            ss=sessions.get(m)
            f,raw=download(t,m,now,ss,include_raw=True)
            try:
                profiles.extend(historical_rules.utc_profile(raw,t,m,now))
            except Exception as exc:legacy_errors.append(dict(ticker=t,reason=type(exc).__name__))
            try:
                if len(f) and pd.Timedelta(0)<=now-ts(f.index[-1])<=pd.Timedelta(hours=6):
                    try:
                        system[t]=system_scan.collect(f,t,m,"H4")
                    except Exception as exc:
                        system_errors.append(dict(ticker=t,reason=type(exc).__name__))
                    extra.extend(h4_extensions(f,t,m))
                    setup_hits.extend(breakouts(f,t,m,'H4'))
            except Exception as exc:
                extra_errors.append(dict(ticker=t,reason=type(exc).__name__))
            try:
                entry = scan_squeeze_h4(f,t,m,now) if enabled('squeeze_H4') else None
                if entry:
                    squeezes.append(entry)
            except Exception as exc:
                print('SQUEEZE_H4_ERROR',t,type(exc).__name__,flush=True)
            try:settled[t]=tracking.resolve(book,t,f,'H4',now)
            except Exception as exc:print('PENDING_H4',t,type(exc).__name__)
            if len(f)>=101 and pd.Timedelta(0)<=now-ts(f.index[-1])<=pd.Timedelta(hours=6):
                try:
                    def context():
                        nonlocal contexts
                        two=aggregate(raw,m,now,ss,hours=2)
                        day=base.legacy.download(t,(now+pd.Timedelta(days=1)).date().isoformat())
                        ctx=multi.context(day,two,ss,f.index[-1])
                        contexts+=1
                        return ctx
                    more,err=multi.detect(f,t,m,context)
                    indications.extend(r for r in more if enabled(r["Strategy"]));checked+=1
                    if err:context_errors.append(dict(ticker=t,reason=err))
                except Exception as exc:
                    context_errors.append(dict(ticker=t,reason=type(exc).__name__))
            try:
                if not f.empty:hooks.extend(opportunities(f,t,m,'H4',now))
            except Exception as exc:
                print('HOOK_DATA_ERROR',t,type(exc).__name__,flush=True)
            if m=='Greek Stocks' and 'greek' not in refs:raise ValueError('Greek reference unavailable')
            if len(f)<250:raise ValueError(f'insufficient H4 history: {len(f)}')
            if now-ts(f.index[-1])>pd.Timedelta(days=5):raise ValueError('stale H4 history')
            d=w.averages(f).iloc[-1];e={name:float(d[f'e{k}']) for k,name in zip((8,21,50,200),('EMA8','EMA21','SMA50','SMA200'))}
            if not all(np.isfinite(list(e.values()))):raise ValueError('invalid EMA')
            trades,signal=compute(f,t,m,refs)
            # Delayed scans cannot portray an older closed bar as a fresh entry.
            if signal and now-ts(signal['date'])>pd.Timedelta(hours=6):signal=None
            price=float(f.Close.iloc[-1]);dist=100*abs(e['EMA8']-e['EMA21'])/e['EMA21']
            rows.append(dict(Ticker=t,Name=item['name'],Market=m,Date=ts(f.index[-1]).isoformat(),Price=price,
                **e,MACD=float(d['macd']),MACDHistogram=float(d['hist']),Distance=dist,
                Direction=signal['direction'] if signal else 'NEUTRAL',Signal=signal,
                ScannedAt=now.isoformat(),Version=VERSION,Timeframe='H4',Bars=len(f),LastBarHours=int(f.hours.iloc[-1])))
            z=stats(trades);bucket=metrics.setdefault(m,{k:0 for k in z})
            for k,v in z.items():bucket[k]+=v
        except Exception as e:errors.append(dict(ticker=t,market=m,error=str(e)[:180]))
        if j%20==0:print('H4_PROGRESS',index,j,len(items),flush=True)
    path=Path('h4_shards')/f'shard-{index}.json';path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(dict(system=system,system_errors=system_errors,profiles=profiles,legacy_hits=legacy_hits,legacy_errors=legacy_errors,setup_breakouts=setup_hits,extensions=extra,extension_errors=extra_errors,version=VERSION,squeeze_on=squeezes,settled=settled,indications=indications,context_errors=context_errors,checked=checked,contexts=contexts,opportunities=hooks,index=index,rows=rows,errors=errors,metrics=metrics),ensure_ascii=False,allow_nan=False))
    print('H4_SHARD',index,len(rows),len(items),flush=True)

def merge():
    obj=json.loads(PLAN.read_text());u=json.loads(UNIVERSE.read_text());parts=[json.loads(p.read_text()) for p in Path('h4_shards').glob('shard-*.json')]
    if len(parts)!=obj['count'] or any(p.get('version')!=VERSION for p in parts):raise ValueError('incompatible H4 shards')
    if {x['index'] for x in parts}!=set(range(obj['count'])):raise ValueError('missing shards')
    rows=[r for p in parts for r in p['rows']];errors=[r for p in parts for r in p['errors']]
    expected={x['ticker']:x['market'] for x in obj['items']}
    found=[(r['Ticker'],r['Market']) for r in rows]+[(r['ticker'],r['market']) for r in errors]
    if len(found)!=len(expected) or dict(found)!=expected:raise ValueError('H4 coverage mismatch')
    old=json.loads(SNAP.read_text()) if SNAP.exists() else {}
    if old.get('version')!=VERSION:old={'observations':old.get('observations',{})}
    cached={r['Ticker']:r for r in old.get('rows',[]) if r['Ticker'] not in expected}
    # No stale signal from a retained snapshot is sent as fresh.
    for r in cached.values():r['Signal']=None;r['Direction']='NEUTRAL'
    cached.update({r['Ticker']:r for r in rows})
    marks=old.get('market_watermarks',{});metrics={}
    for p in parts:
        for m,z in p['metrics'].items():
            b=metrics.setdefault(m,{k:0 for k in z})
            for k,v in z.items():b[k]+=v
    coverage={}
    for m in CONFIG['markets']:
        total=sum(x['market']==m for x in u);ok=sum(r['Market']==m for r in cached.values())
        attempted=sum(x['market']==m for x in obj['items']);success=sum(r['Market']==m for r in rows)
        latest=sum(r['Market']==m and ts(r['Date'])>=ts(obj['markets'][m])-pd.Timedelta(minutes=30) for r in rows) if attempted else 0
        coverage[m]=dict(requested=total,usable=ok,attempted=attempted,fresh_usable=success,latest_completed=latest)
        if attempted and latest>=.5*attempted:marks[m]=obj['markets'][m]
    if not rows or len(rows)<.5*len(expected):raise ValueError('H4 coverage below 50%; previous snapshot preserved')
    recent=[q for q in old.get('opportunities',[]) if q['Ticker'] not in expected and ts(obj['now'])-ts(q['Date'])<=pd.Timedelta(hours=6)]
    recent.extend(q for p in parts for q in p['opportunities'])
    report=dict(opportunities=recent if enabled("hook_H4") else [],version=VERSION,timeframe='H4',updated_at=obj['now'],total=len(u),successful=len(cached),batch_total=len(expected),
        batch_successful=len(rows),coverage=coverage,market_watermarks=marks,rows=sorted(cached.values(),key=lambda r:(r['Signal'] is None,r['Market'],r['Ticker'])),
        errors=errors,historical_metrics=metrics,history_days=720)
    report['settings']=SETTINGS
    for key in ('profiles','legacy_hits','legacy_errors'):report[key]=[r for p in parts for r in p[key]]
    report['setup_breakouts']=[r for p in parts for r in p.get('setup_breakouts',[])]
    report['extensions']=[r for p in parts for r in p['extensions']]
    report['extension_errors']=[r for p in parts for r in p['extension_errors']]
    report['squeeze_on']=[q for p in parts for q in p['squeeze_on']]
    print('SQUEEZE_ON_H4',len(report['squeeze_on']),flush=True)
    report['indications']=[q for p in parts for q in p['indications']]
    report['context_errors']=[q for p in parts for q in p['context_errors']]
    report['checked']=sum(p['checked'] for p in parts)
    report['contexts']=sum(p['contexts'] for p in parts)
    system_scan.merge(report,parts,SNAP)
    tracking.update(report,old,parts)
    print('V3_H4',dict(checked=report['checked'],contexts=report['contexts'],context_errors=len(report['context_errors']),
          indications=len(report['indications']),combinations=len(report['combinations']),stats=len(report['forward_stats'])))
    SNAP.parent.mkdir(exist_ok=True);SNAP.write_text(json.dumps(report,ensure_ascii=False,allow_nan=False))
    print('H4_REPORT='+json.dumps(dict(total=len(u),usable=len(cached),batch_total=len(expected),batch_usable=len(rows),coverage=coverage,
        signals=sum(r['Signal'] is not None for r in rows),hooks_H4=len(recent),historical_metrics=metrics),separators=(',',':')),flush=True)

def selftest():
    f=pd.DataFrame({'Open':100.,'High':102.,'Low':99.,'Close':101.,'Volume':10.},index=pd.date_range('2026-12-11 14:30',periods=7,freq='h',tz='UTC'))
    sessions=[(ts('2026-12-11 14:30'),ts('2026-12-11 21:00'))]
    a=aggregate(f,'US Stocks',ts('2026-12-11 21:10'),sessions)
    assert list(a.hours)==[4,3] and a.index[-1]==pd.Timestamp('2026-12-11 21:00')
    b=aggregate(f,'US Stocks',ts('2026-12-11 18:40'),sessions);assert len(b)==1 and b.index[-1]==pd.Timestamp('2026-12-11 18:30')
    bad=f.drop(f.index[1]);c=aggregate(bad,'US Stocks',ts('2026-12-11 21:10'),sessions);assert list(c.hours)==[3]
    for market in EQUITY:assert schedule(market,now_utc(),14)
    gr=schedule('Greek Stocks',ts('2026-12-28'),10)
    assert not any(a.tz_convert('Europe/Athens').date()==date(2026,12,24) for a,b in gr)
    print('H4_SESSION_SELFTEST_OK',flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('mode',choices=['selftest','plan','scan','merge']);a.add_argument('--force',action='store_true');a.add_argument('--shard',type=int,default=0);q=a.parse_args()
    if q.mode=='selftest':selftest()
    elif q.mode=='plan':plan(q.force)
    elif q.mode=='scan':scan(q.shard)
    else:merge()
