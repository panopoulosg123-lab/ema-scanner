from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch
import pandas as pd
from accumulation import classify, replay
from strategy_settings import SETTINGS
from extra_signals import notify_extensions
from telegram_report import section


def sides(values, close, slopes=(0,0,0)):
    return {e["Strategy"]:e["Direction"] for e in classify(values,slopes,close)}


class Accumulation(TestCase):
    def test_examples(self):
        for values, close, side in [((25.042389,25.003196,24.925372),25.059002,"LONG"),
                                    ((24.520710,24.497349,24.565944),24.482330,"SHORT")]:
            self.assertEqual(sides(values,close),dict(accumulation_18=side,accumulation_19=side))

    def test_filter(self):
        self.assertEqual(sides([100,100.1,95],101,(.1,-.1,3)),dict(accumulation_19="LONG"))
        self.assertEqual(sides([100.1,100,105],99),dict(accumulation_19="SHORT"))
        self.assertEqual(sides([100,100.1,105],101),{})
        self.assertEqual(sides([100,100.1,95],99),{})
        self.assertEqual(sides([100,100.1,100.05],101),dict(accumulation_18="LONG"))
        self.assertEqual(sides([100,100.1,100],99),dict(accumulation_18="SHORT"))
        self.assertEqual(sides([99.75,100.25,99],100),dict(accumulation_19="NEUTRAL"))
        self.assertEqual(sides([99.74,100.26,99],100),{})
        self.assertEqual(sides([100,100.1,99.9],101,(.101,0,0)),{})
        with patch.dict(SETTINGS,accumulation_19=False):
            self.assertEqual(sides([100,100.1,99.9],100),dict(accumulation_18="NEUTRAL"))

    def test_replay_and_delivery(self):
        f=pd.DataFrame(dict(Close=[100.]*59+[100.2],Low=99.,High=101.),
                       index=pd.date_range(end="2026-12-24",periods=60))
        rows=list(replay(f,"ABC","US Stocks",latest=True))
        self.assertEqual(len(rows),2)
        self.assertEqual(rows,list(replay(f,"ABC","US Stocks"))[-2:])
        data=dict(rows=[],accumulations=rows+rows,timeframe="1D")
        messages,sent=[],{}
        for day in [26,25,25]:
            notify_extensions(data,sent,datetime(2026,12,day,tzinfo=timezone.utc),messages.append,lambda:None)
            self.assertEqual(len(messages),0 if day==26 else 2)
        self.assertEqual(section(data,"1D")["accumulation_19"],1)
        self.assertIn("1.8",messages[0])
        self.assertIn("1.9",messages[1])
