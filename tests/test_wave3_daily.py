import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
from wave3_daily import events, STAGES
from extra_signals import extensions
from strategy_settings import EXTRAS, SETTINGS
from scanner_catalog import frames


class DailyWave(unittest.TestCase):
    def bars(self, side):
        c = 100 + side * np.interp(np.arange(260), [0,60,165,190,200,211,219,259],
                                   [0,-3,27,9,10,14,17,40])
        return pd.DataFrame(dict(Close=c, High=c+.1, Low=c-.1),
                            index=pd.bdate_range('2020-01-01', periods=len(c)))

    def test_symmetric_closed_bars(self):
        for side in (-1, 1):
            f = self.bars(side)
            expected = [(205,side,STAGES[1]), (225,side,STAGES[2])]
            self.assertEqual(list(events(f)), expected)
            for n in (199,205,206,225,226):
                self.assertEqual(list(events(f.iloc[:n])), [r for r in expected if r[0]<n])
            f.iloc[190, f.columns.get_loc('Low' if side == 1 else 'High')] = 100-10*side
            self.assertFalse(list(events(f)))

    def test_early_then_breakout(self):
        f = self.bars(1)
        f.iloc[202, f.columns.get_loc('High')] = 115
        self.assertEqual([k for _,_,k in events(f)], list(STAGES))
        with patch.dict(SETTINGS, {k:'off' for k in EXTRAS-set(STAGES)}):
            for i,_,key in events(f):
                self.assertEqual(frames(key),'1D')
                self.assertEqual(SETTINGS[key],'telegram')
                rows = extensions(f,'TEST','US Stocks',f.index[i+1])
                self.assertEqual([(r['Strategy'],r['Date']) for r in rows],
                                 [(key,str(f.index[i].date()))])
