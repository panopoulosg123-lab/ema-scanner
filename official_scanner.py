"""Official two-direction Elliott/EMA/MACD daily alert scanner (no broker orders)."""
import argparse
import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
import numpy as np
import historical_rules
import pandas as pd
import wave3_champion_paper as base
import champion_macd_addon as addon
import champion_macd_paper as paper
import wave3_research as w
from strategy_settings import enabled, champion, SETTINGS
from setup_breakouts import breakouts
from extra_signals import extensions
from daily_squeeze import scan_squeeze
from ema_synod import scan_daily
from accumulation import replay as accumulation_replay
from opportunity_hook import opportunities
from v3_signals import daily_classic
import signal_history as tracking
import system_scan

from scanner_version import VERSION
CONFIG = json.loads(Path('champion_macd_policy.json').read_text())
UNIVERSE = Path('official_universe.json')
# Preserve non-overlap within the same window as the exact five-year replay.
base.FREEZE = pd.Timestamp('2021-12-09')


OPPOSITE = json.loads(Path('elliott_opposite.json').read_text())


def policies(market):
    # Side-specific cooldowns: a second route must never suppress the v2 route.
    a,b=CONFIG['markets'][market],OPPOSITE[market]
    if {a['rule']['side'],b['rule']['side']}!={'LONG','SHORT'}:
        raise ValueError('incomplete Elliott directions')
    return a,b


def latest_signal(f, ticker, market, refs):
    for policy in policies(market):
        if not champion(market,policy["rule"]["side"]):continue
        result=latest_one(f,ticker,market,refs,policy)
        if result is not None:
            return result
    return None


def latest_one(f,ticker,market,refs,policy):
    rule = policy['rule']
    g = base.candidate_signals(f, ticker, market, rule, refs).reset_index(drop=True)
    if g.empty:
        return None
    features = pd.DataFrame(addon.indicators(f, g))
    if len(features) != len(g):
        raise ValueError('unmatched MACD geometry')
    g = g.join(features.set_index('idx'))
    # Same gate and non-overlap convention as the tested market_macd arm.
    trades = paper.simulate(f, g[g[policy['gate']]], rule)
    for trade in reversed(trades):
        date = pd.Timestamp(trade['signal_date'])
        if date != f.index[-1] or trade['status'] != 'pending_entry':
            continue
        # Actual entry is next open, which is unknown on signal date. Do not fabricate it.
        close = float(f.Close.iloc[-1])
        sign = 1 if trade['direction'] == 'LONG' else -1
        risk = sign * (close - trade['stop']) / close
        if not np.isfinite(risk) or trade['stop'] <= 0:
            raise ValueError('invalid stop geometry')
        return {'direction':trade['direction'], 'date':str(date.date()),
                'wave0':float(trade['wave0']), 'wave1':float(trade['wave1']),
                'wave2':float(trade['wave2']), 'stop':float(trade['stop']),
                'close':close, 'indicative_risk_pct':100*float(risk),
                'target_r':float(rule['exit'].split('_')[0][1:]),
                'holding_bars':int(rule['exit'].split('_')[1]),
                'additional':policy is OPPOSITE[market], 'gate':policy['gate'], 'entry_rule':rule['entry'], 'filters':rule['filters'],
                'status':'pending_next_open'}
    return None


def scan_shard(index, count):
    universe = json.loads(UNIVERSE.read_text())
    assert len(universe)==1669 and len({x['ticker'] for x in universe})==len(universe)
    items = universe[index::count]
    end = datetime.now(timezone.utc).date().isoformat()
    refs = {}
    if any(x['market']=='Greek Stocks' for x in items):
        for ticker in ('^ATG','GREK'):
            try:
                f = base.legacy.download(ticker,end)
                if len(f)>=250 and (pd.Timestamp(end)-f.index[-1]).days<=5:
                    refs['greek']=f.Close; break
            except Exception:
                pass
    profiles=[];legacy_hits=[];legacy_errors=[];setup_hits=[];extra=[];extra_errors=[]
    squeezes=[]
    accumulations=[]
    synods=[]; hooks=[]; rows=[]; errors=[]; indications=[]; classic_errors=[]
    book=tracking.read('data/latest.json');settled={}
    system={};system_errors=[]
    for j,item in enumerate(items,1):
        t,market=item['ticker'],item['market']
        try:
            f=base.legacy.download(t,end)
            try:
                pro,hits=historical_rules.scan_daily(f,t,market,end);profiles.extend(pro);legacy_hits.extend(hits)
            except Exception as exc:legacy_errors.append(dict(ticker=t,reason=type(exc).__name__))
            try:
                if not f.empty and (pd.Timestamp(end)-f.index[-1]).days<=4:
                    try:
                        system[t]=system_scan.collect(f,t,market,"1D",end)
                    except Exception as exc:
                        system_errors.append(dict(ticker=t,reason=type(exc).__name__))
                    extra.extend(extensions(f,t,market,end))
                    setup_hits.extend(breakouts(f.loc[f.index<pd.Timestamp(end)],t,market,'1D'))
            except Exception as exc:
                extra_errors.append(dict(ticker=t,reason=type(exc).__name__))
            try:
                if enabled('squeeze_1D') and not f.empty:
                    squeeze = scan_squeeze(f,t,market,end)
                    if squeeze:
                        squeezes.append(squeeze)
            except Exception as exc:
                print('SQUEEZE_DATA_ERROR',t,type(exc).__name__,flush=True)
            try:
                closed = f.loc[f.index < pd.Timestamp(end)]
                if not closed.empty and (pd.Timestamp(end)-closed.index[-1]).days <= 4:
                    accumulations.extend(accumulation_replay(closed,t,market,latest=True))
            except Exception as exc:
                extra_errors.append(dict(ticker=t,reason="accumulation "+type(exc).__name__))
            try:
                if enabled("synod"):synods.extend(scan_daily(f,t,market,end))
            except Exception as exc:
                print('SYNOD_DATA_ERROR',t,type(exc).__name__,flush=True)
            try:settled[t]=tracking.resolve(book,t,f,'1D',end)
            except Exception as exc:print('PENDING_DAILY',t,type(exc).__name__)
            try:
                if not f.empty:hooks.extend(opportunities(f,t,market,'1D',pd.Timestamp(end,tz='UTC')))
            except Exception as exc:
                print('HOOK_DATA_ERROR',t,type(exc).__name__,flush=True)
            # Run independently, even when Elliott history or references are unavailable.
            try:
                if enabled("classic") and not f.empty:
                    classic = daily_classic(f,t,market,end)
                    if classic is not None:
                        indications.append(classic)
            except Exception as exc:
                classic_errors.append(t)
                print('CLASSIC_DATA_ERROR',t,type(exc).__name__,flush=True)
            if market=='Greek Stocks' and 'greek' not in refs:
                raise ValueError('Greek market reference unavailable')
            if len(f)<250: raise ValueError('insufficient daily history')
            date=f.index[-1]
            if not 0 < (pd.Timestamp(end)-date).days <= 5:
                raise ValueError('stale daily data')
            d=w.averages(f).iloc[-1]
            e={name:float(d[f'e{k}']) for k,name in zip((8,21,50,200),('EMA8','EMA21','SMA50','SMA200'))}
            if not all(np.isfinite(list(e.values()))):raise ValueError('invalid EMA')
            signal=latest_signal(f,t,market,refs)
            price=float(f.Close.iloc[-1]);dist=100*abs(e['EMA8']-e['EMA21'])/e['EMA21']
            rows.append({'Ticker':t,'Name':item['name'],'Market':market,'Date':str(date.date()),'Price':price,
                         **e,'MACD':float(d['macd']),'MACDHistogram':float(d['hist']), 'Distance':dist,
                         'Direction':signal['direction'] if signal else 'NEUTRAL','Signal':signal,
                         'ScannedAt':datetime.now(timezone.utc).isoformat(),'Version':VERSION})
        except Exception as e:
            errors.append({'ticker':t,'market':market,'error':str(e)[:180]})
        if j%20==0:print('OFFICIAL_PROGRESS',index,j,len(items),flush=True)
    path=Path('shards')/f'shard-{index}.json';path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps({'system':system,'system_errors':system_errors,'profiles':profiles,'legacy_hits':legacy_hits,'legacy_errors':legacy_errors,'setup_breakouts':setup_hits,'extensions':extra,'extension_errors':extra_errors,'squeeze_on':squeezes,'ema_synods':synods,'accumulations':accumulations,'settled':settled,'opportunities':hooks,'indications':indications,
                                'classic_errors':classic_errors,'index':index,'count':count,'total':len(universe),
                                'batch_total':len(items),'rows':rows,'errors':errors,'version':VERSION},ensure_ascii=False,allow_nan=False))
    print('OFFICIAL_SHARD',index,len(rows),len(items),flush=True)


def merge(count):
    items=json.loads(UNIVERSE.read_text());expected={x['ticker']:x['market'] for x in items}
    parts=[json.loads(x.read_text()) for x in Path('shards').glob('shard-*.json')]
    if {p['index'] for p in parts}!=set(range(count)) or len(parts)!=count or any(p['version']!=VERSION for p in parts):
        raise ValueError('incomplete or incorrect shards; old snapshot preserved')
    rows=[r for p in parts for r in p['rows']];errors=[r for p in parts for r in p['errors']]
    found=[(r['Ticker'],r['Market']) for r in rows]+[(r['ticker'],r['market']) for r in errors]
    if len(found)!=len(expected) or dict(found)!=expected:raise ValueError('coverage mismatch')
    coverage={}
    for market in CONFIG['markets']:
        total=sum(x==market for x in expected.values());ok=sum(r['Market']==market for r in rows)
        coverage[market]={'requested':total,'usable':ok}
    if len(rows)<.8*len(items) or any(v['usable']<.5*v['requested'] for v in coverage.values()):
        raise ValueError('insufficient coverage; old snapshot preserved')
    result={'opportunities':[q for p in parts for q in p['opportunities']],'version':VERSION,'timeframe':'1D','updated_at':datetime.now(timezone.utc).isoformat(),'total':len(items),'successful':len(rows),
            'batch_successful':len(rows),'batch_total':len(items),'coverage':coverage,'workers_completed':count,'workers_expected':count,
            'rows':sorted(rows,key=lambda r:(r['Signal'] is None,r['Market'],r['Ticker'])),'errors':errors}
    for key in ('profiles','legacy_hits','legacy_errors'):result[key]=[r for p in parts for r in p[key]]
    result['setup_breakouts']=[r for p in parts for r in p.get('setup_breakouts',[])]
    result['extensions']=[r for p in parts for r in p['extensions']]
    result['extension_errors']=[r for p in parts for r in p['extension_errors']]
    result['settings']=SETTINGS
    result['opportunities']=[r for r in result['opportunities'] if enabled('hook_'+r['Timeframe'])]
    result['squeeze_on'] = [r for p in parts for r in p['squeeze_on']]
    print('SQUEEZE_ON',len(result['squeeze_on']),flush=True)
    result['accumulations'] = [r for p in parts for r in p['accumulations']]
    result['accumulation_breakouts'] = True
    result['synod_rules'] = 'triple-v3'
    result['ema_synods'] = [r for p in parts for r in p['ema_synods']]
    print('EMA_SYNODS',len(result['ema_synods']),flush=True)
    result['indications'] = [r for p in parts for r in p['indications']]
    result['classic_errors'] = [t for p in parts for t in p['classic_errors']]
    print('CLASSIC_DAILY',len(result['indications']),'ERRORS',len(result['classic_errors']),flush=True)
    target=Path('data/latest.json');target.parent.mkdir(exist_ok=True)
    system_scan.merge(result,parts,target)
    tracking.update(result,{'observations':tracking.read(target)},parts)
    print('V3_DAILY_STATS',len(result['forward_stats']),len(result['combinations']))
    target.write_text(json.dumps(result,ensure_ascii=False,allow_nan=False))
    print('OFFICIAL_REPORT='+json.dumps({'total':len(items),'usable':len(rows),'coverage':coverage,'hooks_1D':sum(q['Timeframe']=='1D' for q in result['opportunities']),'hooks_1W':sum(q['Timeframe']=='1W' for q in result['opportunities']),'signals':sum(r['Signal'] is not None for r in rows)},separators=(',',':')),flush=True)


def selftest():
    paper.selftest()
    base.FREEZE=pd.Timestamp('2021-12-09')
    rng=np.random.default_rng(42);n=1600;x=np.arange(n)
    c=100+8*np.sin(x/17)+3*np.sin(x/4)+np.cumsum(rng.normal(0,.35,n))
    f=pd.DataFrame({'Open':c,'High':c+1,'Low':c-1,'Close':c,'Volume':100000},index=pd.date_range('2020-01-01',periods=n))
    for market,policy in CONFIG['markets'].items():
        for cut in (1000,1300,1600):
            z=f.iloc[:cut];refs={'greek':z.Close}
            signal=latest_signal(z,'TEST',market,refs)
            if signal:
                match=next(v for v in policies(market) if v['rule']['side']==signal['direction'])
                assert signal['date']==str(z.index[-1].date()) and signal['gate']==match['gate']
    print('OFFICIAL_SELFTEST_OK',flush=True)

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('mode',choices=('selftest','scan','merge'));a.add_argument('--shard',type=int,default=0);a.add_argument('--count',type=int,default=18);q=a.parse_args()
    if q.mode=='selftest':selftest()
    elif q.mode=='scan':scan_shard(q.shard,q.count)
    else:merge(q.count)
