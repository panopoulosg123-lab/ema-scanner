import unittest
from unittest.mock import patch
import pandas as pd
import numpy as np
import hook25 as h
from extra_signals import extensions, notify_extensions
from strategy_settings import EXTRAS, SETTINGS
from scanner_catalog import frames


class DailyHook(unittest.TestCase):
    def bars(self, side, gap, last=3):
        hist = np.array([1.]*40 + gap)*side
        c = np.full(len(hist),100.)
        c[-1] += side*last
        f = pd.DataFrame(dict(Close=c,Open=c,High=c+1,Low=c-1),
                         index=pd.bdate_range('2024-01-01',periods=len(c)))
        return f, pd.DataFrame(dict(m=hist-side*4,h=hist),index=f.index)

    def test_independent_and_delivery(self):
        for side in (-1,1):
            f,g = self.bars(side,[.5,.4,.6]+[.6]*10)
            with patch.object(h,'macd',return_value=g):
                self.assertEqual(list(h.events(f)),[(40,side,h.APPROACH),(42,side,h.HOOK),(52,side,h.BREAK)])
            with patch.object(h,'macd',return_value=g.iloc[:43]), patch.dict(
                    SETTINGS,{k:'off' for k in EXTRAS-set(h.LABELS)}):
                rows = extensions(f,'TEST','US Stocks',f.index[43])
            row, = rows
            self.assertEqual(row['Strategy'],h.HOOK)
            self.assertFalse(row['Divergence'])
            self.assertIsNone(row['SMA200'])
            self.assertEqual(frames(h.HOOK),'1D')
            now = f.index[42].tz_localize('UTC')+pd.Timedelta(days=1)
            sent, msg = {}, []
            for _ in range(2):
                notify_extensions(dict(timeframe='1D',extensions=rows),sent,now,msg.append,lambda:None)
            self.assertEqual(len(msg),1)
            self.assertIn('χωρίς διαφωνία',msg[0])

    def test_cancel_timeout_and_same_bar(self):
        for seq,expected in [([.2,0,.4],[h.APPROACH]),([.2,-.1,.4],[h.APPROACH]),
                             ([.51,.6],[]),([.4,.8],[h.APPROACH,h.HOOK,h.BREAK]),
                             ([.4]+[.8]*12,[h.APPROACH,h.HOOK])]:
            f,g = self.bars(1,seq)
            with patch.object(h,'macd',return_value=g):
                self.assertEqual([k for _,_,k in h.events(f)],expected)

    def test_divergence_is_known_only_after_two_bars(self):
        f,g = self.bars(1,[.3,.6])
        f.iloc[32, f.columns.get_loc('Low')] = 97
        f.iloc[38, f.columns.get_loc('Low')] = 96
        g.iloc[38, g.columns.get_loc('m')] = -2
        with patch.object(h,'macd',return_value=g):
            self.assertTrue(all(r[3] for r in h.signals(f)))
