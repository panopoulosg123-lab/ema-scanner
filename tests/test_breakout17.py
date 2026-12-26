from datetime import datetime, timezone
from unittest import TestCase
from unittest.mock import patch
import pandas as pd
from setup_breakouts import accumulation_breakouts, breakouts, ACC_BREAKS
from extra_signals import notify_extensions
from telegram_report import section
from strategy_settings import SETTINGS


class Breakouts17(TestCase):
    def setUp(self):
        self.f = pd.DataFrame(dict(Close=[100.]*59+[100.2]*5+[102.],
                                   High=[101.]*64+[103.], Low=99.),
                              index=pd.date_range(end="2026-12-24", periods=65))

    def test_first_close_and_grouping(self):
        rows=list(accumulation_breakouts(self.f,"ABC","US Stocks"))
        self.assertEqual(len(rows),2)
        for row in rows:
            self.assertEqual(row["Direction"],"LONG")
            self.assertIn("2026-12-19",row["Setup"])
            self.assertNotIn("2026-12-18",row["Setup"])
            self.assertEqual(row["Setup"].count("(101)"),5)
        self.assertFalse(any(r.get("Source") for r in breakouts(self.f,"ABC","US Stocks","H4")))
        data=dict(timeframe="1D",rows=[],setup_breakouts=rows)
        sent,messages={},[]
        with patch.dict(SETTINGS,squeeze_1D=False,synod=False):
            for _ in range(2):
                notify_extensions(data,sent,datetime(2026,12,25,tzinfo=timezone.utc),messages.append,lambda:None)
            self.assertEqual(len(messages),2)
            for name in ACC_BREAKS.values():
                self.assertEqual(section(data,"1D")[name],1)

    def test_touch_and_reversal(self):
        f=self.f
        f.iloc[-1,0]=101.
        self.assertFalse(list(accumulation_breakouts(f,"ABC","US Stocks")))
        f.iloc[-2,0]=102.
        f.iloc[-1,0]=98.
        with patch("accumulation.replay",side_effect=lambda f,*a,**kw:
                   [dict(Strategy="accumulation_18",Date=str(f.index[-1].date()))] if len(f)==60 else []):
            self.assertFalse(list(accumulation_breakouts(f,"ABC","US Stocks")))
            f.iloc[-2,0]=100.
            self.assertEqual(list(accumulation_breakouts(f,"ABC","US Stocks"))[0]["Direction"],"SHORT")
