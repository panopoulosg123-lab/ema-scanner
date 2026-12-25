"""No network or real dispatch. Closed-bar, direction, persistence and delivery checks."""
import unittest
from unittest.mock import patch
from datetime import datetime,timezone,timedelta
import numpy as np
import pandas as pd
import official_h4 as h
import official_scanner as day
import telegram_h4
import telegram_alerts
import v3_signals as v
import signal_history as tr
from telegram_v3 import notify_extra
from scanner_version import VERSION

NOW=datetime(2026,12,14,12,30,tzinfo=timezone.utc)
def snapshot(side='SHORT',tf='H4'):
    dt='2026-12-14 12:00:00' if tf=='H4' else '2026-12-13'
    item=dict(Ticker='TEST',Timeframe=tf,Direction=side,Market='US Stocks',Date=dt,Close=100.)
    return dict(rows=[],version=VERSION,timeframe=tf,updated_at=NOW.isoformat(),
                opportunities=[item],indications=[dict(item,Strategy='swing',Level=102.)] if tf=='H4' else [])

def bars(n=220):
    idx=pd.date_range(end='2026-12-14 12:00',periods=n,freq='4h')
    c=np.arange(n)*.01+99
    return pd.DataFrame(dict(Close=c,Open=c,High=c+.1,Low=c-.1,Volume=100.),index=idx)

class Multi(unittest.TestCase):
    def test_six_markets_two_directions(self):
        self.assertEqual(len(day.CONFIG['markets']),6)
        for mk in day.CONFIG['markets']:
            old,new=day.policies(mk)
            self.assertEqual({old['rule']['side'],new['rule']['side']},{'LONG','SHORT'})
            self.assertIsNot(old['rule'],new['rule'])
            self.assertEqual(new['gate'],old['gate'])
            self.assertEqual(dict(new['rule'],side=old['rule']['side']),old['rule'])
            with patch.object(h,'compute_one',side_effect=[([1],None),([2],{'s':2})]) as route:
                self.assertEqual(h.compute(None,'T',mk,{}),([1,2],{'s':2}))
                self.assertEqual(route.call_count,2)
            with patch.object(day,'latest_one',side_effect=[None,{'direction':new['rule']['side']}]):
                self.assertEqual(day.latest_signal(None,'T',mk,{})['direction'],new['rule']['side'])
    def test_official_message_for_each_route(self):
        for tf,mod,stamp in [('1D',telegram_alerts,'2026-12-13'),('H4',telegram_h4,'2026-12-14T12:00:00+00:00')]:
            for market in day.CONFIG['markets']:
                for index,policy in enumerate(day.policies(market)):
                    side=policy['rule']['side']
                    q=dict(date=stamp,close=100,wave0=90,wave1=104,wave2=99,stop=98,holding_bars=20,
                           target_r=3,direction=side,status='pending_next_open',additional=bool(index))
                    r=dict(Date=stamp,Ticker='TEST',Signal=q,Market=market,Timeframe=tf,Version=VERSION)
                    data=dict(version=VERSION,timeframe=tf,rows=[r])
                    a=mod.candidates(data,{},NOW)
                    self.assertEqual(len(a),1)
                    self.assertFalse(mod.candidates(data,{a[0][0]:stamp},NOW))
                    self.assertIn(side,mod.digest(r,q))
                    self.assertEqual('Νέα κατεύθυνση' in mod.digest(r,q),bool(index))
    def test_close_only_h2_and_h4(self):
        idx=pd.date_range('2026-12-14 14:30',periods=7,tz='UTC',freq='h')
        a=pd.DataFrame(dict(Open=4.,Close=4.,Low=3.,High=5.,Volume=10.),index=idx)
        ss=[(idx[0],idx[-1]+pd.Timedelta(minutes=30))]
        for hrs,want in [(2,[2,2]),(4,[4])]:
            self.assertEqual(list(h.aggregate(a,'US ETFs',h.ts('2026-12-14 18:36'),ss,hrs).hours),want)
        self.assertEqual(list(h.aggregate(a,'US ETFs',h.ts('2026-12-14 21:15'),ss,2).hours),[2,2,2,1])
    def test_no_future_daily_or_weekly(self):
        d=bars(4200).resample('D').agg(dict(Open='first',High='max',Low='min',Close='last')).dropna()
        f=bars();tm=f.index[-1]
        a=v.context(d,f,None,tm)
        self.assertLessEqual(a['wt'][-1],tm)
        self.assertLessEqual(a['dt'][-1],tm)
        d.loc[d.index[-1],'Close']=1e6
        b=v.context(d,f,None,tm)
        for field in ('dm','wm'):np.testing.assert_equal(a[field],b[field])
    def test_single_break(self):
        for s in (-1,1):
            points={1:(s,0,100.)}
            self.assertEqual(v.price_break(np.array([100-s,100,100+s]),points,s),100)
            self.assertIsNone(v.price_break(np.array([100-s,100,100+s,100,100+s]),points,s))
            self.assertIsNone(v.price_break(np.array([100-s,100]),points,s))
    def test_hidden_symmetric_and_fallback(self):
        for s in (1,-1):
            f=bars();g=v.averages(f)
            g.loc[f.index[[-40,-3,-1]],'macd']=np.array([-1.,-2.,-.3])*s
            p={190:(-s,180,100-4*s),201:(s,195,100+6*s),219:(-s,217,100-3*s)}
            with patch.object(v,'averages',return_value=g),patch.object(v,'macd_pivots',return_value=p):
                rows,err=v.detect(f,'TEST','US Stocks',lambda:1/0)
                self.assertEqual([x['Direction'] for x in rows if x['Strategy']=='hidden'],[v.side(s)])
                self.assertIn('ZeroDivisionError',err)
    def test_sync_and_ema_are_distinct(self):
        for s in (1,-1):
            f=bars();f['Low']=99.;f['High']=101.;f['Close']=100.
            f.loc[f.index[-1],'Close']=100.+3*s
            g=v.averages(f)
            g['macd']=-s;g['hist']=s;g['e8']=100+2*s;g['e21']=100+s;g['e50']=100.
            e=dict(s=s,i=217,k=216,hidden=False,pivot=100-2*s)
            a=dict(wt=pd.date_range(end=f.index[-1]-pd.Timedelta(days=1),periods=60,freq='7D'),wm=[s]*60,
                   dt=f.index,dm=[-s]*220,it=f.index,im=[s]*220)
            with patch.object(v,'daily_leg',return_value=200):
                self.assertEqual(v.follow(f.iloc[:-2],g.iloc[:-2],e,a),['fractal'])
                self.assertFalse(v.follow(f,g,e,a))
                e['hidden']=True
                self.assertEqual(v.follow(f,g,e,a),['ema3'])
                f.loc[f.index[-2],'Low' if s==1 else 'High']=e['pivot']
                self.assertFalse(v.follow(f,g,e,a))
    def test_extra_receipt_rejection_retry_and_stale(self):
        data=snapshot()
        tr.update(data,{},[])
        sent={};messages=[]
        def run(clock,deliver):
            notify_extra(data,'H4',sent,clock,telegram_alerts.MARKETS,deliver,lambda:None)
        with self.assertRaises(RuntimeError):run(NOW,lambda msg:(_ for _ in ()).throw(RuntimeError()))
        self.assertFalse(sent)
        run(NOW+timedelta(hours=7),messages.append)
        self.assertFalse(messages)
        run(NOW,messages.append);run(NOW,messages.append)
        self.assertEqual(len(messages),1);self.assertEqual(len(sent),2)
        self.assertIn('Πολλαπλή',messages[0]);self.assertIn('SHORT',messages[0])
        self.assertIn('102',messages[0])
    def test_multi_digest_and_daily_combo(self):
        data=snapshot(tf='1D')
        data['rows']=[dict(Ticker='TEST',Market='US Stocks',Signal=dict(direction='SHORT',
            date='2026-12-13',close=100,stop=110,target_r=2,holding_bars=20))]
        tr.update(data,{},[])
        msgs=[];notify_extra(data,'1D',{},NOW,{},msgs.append,lambda:None)
        self.assertEqual(len(msgs),1)
        data=snapshot();data['opportunities']=[]
        data['indications']=[dict(data['indications'][0],Ticker='T'+str(i)) for i in range(300)]
        sent={};msgs=[]
        notify_extra(data,'H4',sent,NOW,telegram_alerts.MARKETS,msgs.append,lambda:None)
        self.assertEqual(len(sent),300)
        self.assertGreater(len(msgs),1)
        self.assertTrue(all(len(m.encode('utf-16-le'))<=8192 for m in msgs))
    def test_tracking_one_record_next_open_and_maturity(self):
        d=snapshot(side='LONG');tr.update(d,{},[]);tr.update(d,d,[])
        self.assertEqual(len(d['observations']['TEST']),1)
        f=bars();f.index+=pd.Timedelta(hours=80)
        f.loc[f.index[-20:],'Open']=99.
        updates=tr.resolve(d['observations'],'TEST',f,'H4',NOW)
        k=next(iter(updates))
        self.assertAlmostEqual(updates[k]['fixed'],100*(float(f.Close.iloc[-1])/99.-1)-.3,5)
        tr.update(d,d,[{'settled':{'TEST':updates}}])
        self.assertEqual(len(d['forward_stats']),3)
        self.assertTrue(all(x['closed']==1 for x in d['forward_stats']))
        self.assertFalse(tr.resolve(d['observations'],'TEST',f,'H4',NOW))


class DailyClassic(unittest.TestCase):
    def series(self, sign):
        x = np.arange(281)
        price = 110 + sign * (.12*x + (9-.02*x)*np.sin(x/6))
        return pd.DataFrame(dict(Close=price, Low=price-1, High=price+1, Open=price),
                            index=pd.date_range(end=NOW.date(), periods=len(x)))

    def check(self, f, today=NOW.date()):
        return v.daily_classic(f, 'TEST', 'US Stocks', today)

    def test_real_cross_no_lookahead_and_no_replay(self):
        for sign, side in [(1, 'SHORT'), (-1, 'LONG')]:
            f = self.series(sign)
            self.assertIsNone(self.check(f, f.index[-2]))
            row = self.check(f)
            self.assertEqual(row['Direction'], side)
            self.assertEqual(row['Date'], '2026-12-13')
            self.assertLess(row['PriorDate'], row['PivotDate'])
            self.assertLess(row['PivotDate'], row['Date'])
            g = v.averages(f)
            self.assertEqual(row['MACD1'], g.macd.loc[row['PriorDate']])
            self.assertEqual(row['MACD2'], g.macd.loc[row['PivotDate']])
            self.assertGreater(sign * g['hist'].iloc[-3], 0)
            self.assertLess(sign * g['hist'].iloc[-2], 0)
            self.assertIsNone(self.check(f, NOW.date()+timedelta(days=1)))
            self.assertIsNone(self.check(f.iloc[:-2]))
            f.iloc[-1] = 100000
            self.assertEqual(row, self.check(f))

    def test_any_zero_line_position_and_strict_inequalities(self):
        for kind in (1, -1):
            f = self.series(kind).iloc[:-1]
            g = v.averages(f)
            pts = {100:(kind,90,100.), 140:(-kind,130,100.), 200:(kind,190,101.),
                   230:(-kind,215,100.), 279:(kind,274,101.+kind)}
            with patch.object(v, 'macd_pivots', return_value=pts), patch.object(v, 'averages', return_value=g):
                for a,b in [(2,1),(-1,-2),(1,-1),(0,-1),(1,0)]:
                    g.loc[f.index[[190,274]], 'macd'] = [kind*a,kind*b]
                    row = self.check(f)
                    self.assertEqual((row['MACD1'],row['MACD2']), (kind*a,kind*b))
                for a,b in [(1,1),(1,2),(np.nan,1)]:
                    g.loc[f.index[[190,274]], 'macd'] = [kind*a,kind*b]
                    self.assertIsNone(self.check(f))
                g.loc[f.index[[90,190,274]], 'macd'] = [kind*3,kind*2,kind]
                pts[279] = (kind,274,101.)
                self.assertIsNone(self.check(f))  # never skip an equal pivot
                pts[279] = (kind,274,101.-kind)
                self.assertIsNone(self.check(f))  # hidden pattern is separate
                del pts[279]
                self.assertIsNone(self.check(f))

    def test_independent_telegram_confirm_retry_and_dedup(self):
        for kind in (1,-1):
            r = self.check(self.series(kind))
            data = snapshot(tf='1D')
            data.update(opportunities=[], indications=[r])
            tr.update(data,{},[])
            self.assertEqual(data['forward_stats'][0]['Strategy'],'classic')
            self.assertFalse(data['combinations'])
            sent, msgs = {}, []
            def run(callback, now=NOW):
                notify_extra(data,'1D',sent,now,telegram_alerts.MARKETS,callback,lambda:None,standalone_classic=True)
            notify_extra(data,'1D',sent,NOW,telegram_alerts.MARKETS,msgs.append,lambda:None)
            self.assertEqual((msgs,sent),([],{}))
            run(msgs.append, NOW+timedelta(days=1))
            self.assertFalse(msgs)
            with self.assertRaises(RuntimeError):
                run(lambda _: (_ for _ in ()).throw(RuntimeError('mock rejection')))
            self.assertFalse(sent)
            run(msgs.append)
            run(msgs.append)
            self.assertEqual(len(msgs),1)
            self.assertEqual(list(sent),['v3-classic|1D|TEST|'+r['Direction']+'|'+r['Date']])
            for s in (r['PriorDate'], r['PivotDate'], r['Date'], 'MACD', 'Signal',
                      'Καθοδική' if kind==1 else 'Ανοδική'):
                self.assertIn(s,msgs[0])

    def test_shared_symbol_has_a_distinct_receipt(self):
        data = snapshot(tf='1D')
        data['indications'] = [self.check(self.series(1))]
        tr.update(data,{},[])
        sent, msgs = {}, []
        notify_extra(data,'1D',sent,NOW,telegram_alerts.MARKETS,msgs.append,lambda:None)
        self.assertEqual(len(sent),1)
        self.assertTrue(next(iter(sent)).startswith('v3-multi|'))
        notify_extra(data,'1D',sent,NOW,telegram_alerts.MARKETS,msgs.append,lambda:None,standalone_classic=True)
        self.assertEqual(len(sent),2)
        self.assertEqual(sum(k.startswith('v3-classic|') for k in sent),1)
        self.assertIn('classic + hook', data['combinations'][0]['Strategies'])
