import unittest
from unittest.mock import patch, Mock
import numpy as np
import pandas as pd
import daily_structure_alerts as alerts
from daily_context import indicators, assessment, pullbacks, message


class ContextTest(unittest.TestCase):
    def setUp(self):
        c = np.arange(220.) + 100
        self.f = pd.DataFrame(dict(Close=c, Low=c-1, High=c+1),
                              index=pd.date_range('2025-01-01', periods=len(c), tz='UTC'))
        self.e = dict(date=self.f.index[-3].isoformat(), direction='LONG',
                      level=310., invalid=300., stage='BREAKOUT',price=317.)

    def test_state_and_persistent_invalidation(self):
        d = indicators(self.f)
        d[['HistEMA9','HistSMA9']] = 1.
        self.assertEqual(assessment(self.f,d,self.e,217)['Status'],'ACTIVE')
        self.e['level']=320.
        self.assertEqual(assessment(self.f,d,self.e,217)['Status'],'CONFLICT')
        self.f.iloc[218,0]=299.
        self.assertEqual(assessment(self.f,d,self.e,219)['Status'],'INVALIDATED')
        self.assertEqual(assessment(self.f,d,self.e,217)['Status'],'CONFLICT')

    def test_mirror_cross_and_histogram(self):
        for sign,key in [(1,'bullish_pullback'),(-1,'bearish_pullback')]:
            f=self.f.copy()
            c=200+sign*np.arange(220.)*.2
            c[-12:-1]-=sign*9
            f['Close']=c
            f['Low']=c-.3
            f['High']=c+.3
            f.iloc[-1,0]+=sign*30
            f.iloc[-1,1:]=[f.Close.iloc[-1]-.3,f.Close.iloc[-1]+.3]
            d=indicators(f)
            events=pullbacks(f,d)
            self.assertEqual(events[-1]['strategy'],key)
            self.assertEqual(events[-1]['date'],f.index[-1].isoformat())
            self.assertEqual(events[:-1],pullbacks(f.iloc[:-1],indicators(f.iloc[:-1])))
            d.loc[f.index[-1],'HistSMA9']=-d.HistEMA9.iloc[-1]
            ctx=assessment(f,d,events[-1],219)
            self.assertEqual(ctx['Status'],'CONFLICT')
            self.assertIn('διαφωνία',message('TEST',events[-1],ctx))

    def test_delivery(self):
        sent={}
        send,save=Mock(),Mock()
        self.e['date']=self.f.index[-1].isoformat()
        now=self.f.index[-1]+pd.Timedelta(days=1)
        with patch.object(alerts.Path,'read_text',return_value='[{"ticker":"TEST","market":"US Stocks"}]'), \
             patch.object(alerts.yf,'Ticker') as yf, patch.object(alerts,'publish') as publish, \
             patch.object(alerts,'reversals',return_value=[self.e]):
            yf.return_value.history.return_value=self.f
            for _ in range(2):
                alerts.notify_daily_structure(sent,now,send,save)
            self.assertEqual(send.call_count,1)
            self.assertIn('Level: 310 | Close: 319',send.call_args.args[0])
            self.assertEqual(publish.call_args.args[-1][0]['Age'],0)
            self.assertIn('structure-1D|TEST|LONG|BREAKOUT|'+self.e['date'],sent)
