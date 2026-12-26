import unittest
from unittest.mock import patch, Mock
import numpy as np
import pandas as pd
import daily_structure_alerts as alerts
from daily_context import indicators, assessment, continuations, message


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

    def test_reject_old_recross(self):
        for sign,key in [(1,'bullish_continuation'),(-1,'bearish_continuation')]:
            f=self.f.copy()
            c=200+sign*np.arange(220.)*.2
            c[-12:-1]-=sign*9
            f['Close']=c
            f['Low']=c-.3
            f['High']=c+.3
            f.iloc[-1,0]+=sign*30
            f.iloc[-1,1:]=[f.Close.iloc[-1]-.3,f.Close.iloc[-1]+.3]
            d=indicators(f)
            events=continuations(f,d)
            self.assertFalse(events)

    def test_order_and_price_piercing_in_both_directions(self):
        for sign,key in [(1,'bullish_continuation'),(-1,'bearish_continuation')]:
            f=self.f.copy()
            d=indicators(f)
            d["SMA200"]=100-sign*10.
            d["SMA50"]=100+sign*np.arange(220)*.001
            d["EMA21"]=100+sign*2.
            d["EMA8"]=100+sign*3.
            d["Close"]=100+sign*4.
            d["HistEMA9"]=d["HistSMA9"]=0.
            for k,values in {
                "EMA8":[2.6,2.2,1.9,2,2.1,2.4],
                "EMA21":[2,1.95,1.85,1.9,1.95,2],
                "Close":[2,-4,-1,2.3,2.4,3],
            }.items():
                d.loc[d.index[-6:],k]=100+sign*np.array(values)
            d.loc[d.index[-6:],"HistEMA9"]=sign*np.array([-.1,-.2,-.4,-.3,-.2,-.1])
            f["Close"]=d.Close
            f["Low"],f["High"]=d.Close-.1,d.Close+.1
            event,=continuations(f,d)
            self.assertEqual(event["strategy"],key)
            self.assertEqual(event["date"],f.index[-1].isoformat())
            self.assertFalse(continuations(f.iloc[:-1],d.iloc[:-1]))
            ctx=assessment(f,d,event,219)
            self.assertEqual(ctx["Status"],"ACTIVE")
            self.assertIn(event["correction"],message("TEST",event,ctx))
            d.loc[f.index[-1],"HistSMA9"]=-d.HistEMA9.iloc[-1]
            self.assertIn("διαφωνία",assessment(f,d,event,219)["Reason"])
            for name, value in [("EMA8",d.EMA21.iloc[-4]),("EMA21",d.SMA50.iloc[-4]-sign)]:
                broken=d.copy()
                broken.loc[f.index[-4],name]=value
                self.assertFalse(continuations(f,broken))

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

    def test_receipt_migration(self):
        from strategy_settings import SETTINGS
        self.assertNotIn("bullish_pullback",SETTINGS)
        self.assertNotIn("bearish_pullback",SETTINGS)
        self.assertTrue(SETTINGS["bullish_continuation"])
        self.assertTrue(SETTINGS["bearish_continuation"])
        event=dict(self.e,strategy="bullish_continuation",stage="CONTINUATION",
                   date=self.f.index[-1].isoformat(),correction="2025-08-01")
        ctx=assessment(self.f,indicators(self.f),event,219)
        ctx["Age"]=0
        now=self.f.index[-1]+pd.Timedelta(days=1)
        send=Mock()
        key="bullish_pullback-1D|TEST|LONG|CONTINUATION|"+event["date"]
        with patch.object(alerts.Path,"read_text",return_value='[{"ticker":"TEST","market":"US Stocks"}]'), \
             patch.object(alerts.yf,"Ticker") as yf, patch.object(alerts,"publish"), \
             patch.object(alerts,"recent",return_value=[(event,ctx)]):
            yf.return_value.history.return_value=self.f
            alerts.notify_daily_structure({key:"old"},now,send,Mock())
            send.assert_not_called()
            sent={}
            for _ in range(2):
                alerts.notify_daily_structure(sent,now,send,Mock())
            send.assert_called_once()
            self.assertIn("Bullish Continuation",send.call_args.args[0])
