import unittest
from unittest.mock import patch
import pandas as pd
import numpy as np
from wave_degree import events, KEYS, LABELS
from extra_signals import extensions, notify_extensions
from strategy_settings import EXTRAS, SETTINGS
from scanner_catalog import frames


class DegreeTests(unittest.TestCase):
    def test_closed_periods_and_delivery(self):
        x = np.arange(860)
        path = np.interp(x, [0,150,220,265,300,335,445,480,520,560,630,680,715,859],
                         [105,80,102,90,110,93,135,118,144,122,147,146,127,132])
        for sign in (1,-1):
            c = 110 + sign*(path-110)
            f = pd.DataFrame(dict(Close=c,High=c+.1,Low=c-.1),
                             index=pd.bdate_range('2018-01-01',periods=len(x)))
            expected = list(zip([284,350,575,631], [sign]*3+[-sign], KEYS))
            self.assertEqual(list(events(f)),expected)
            for i,side,key in expected:
                self.assertEqual(frames(key),'1D')
                self.assertEqual(SETTINGS[key],'telegram')
                for end in (i,i+1):
                    self.assertEqual(list(events(f.iloc[:end])),[e for e in expected if e[0]<end])
                with patch.dict(SETTINGS,{k:'off' for k in EXTRAS-set(KEYS)}):
                    rows = extensions(f,'TEST','US Stocks',f.index[i+1])
                self.assertEqual([r['Strategy'] for r in rows],[key])
                sent, messages = {}, []
                now = f.index[i].tz_localize('UTC') + pd.Timedelta(days=1)
                for _ in range(2):
                    notify_extensions(dict(timeframe='1D',extensions=rows),sent,now,
                                      messages.append,lambda:None)
                self.assertEqual(len(messages),1)
                self.assertIn(LABELS[key],messages[0])
                self.assertIn('LONG' if side==1 else 'SHORT',messages[0])
