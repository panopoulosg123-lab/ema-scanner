import unittest
from datetime import datetime, timezone
import pandas as pd
from daily_squeeze import entered, scan_squeeze, notify_squeeze, VERSION


class SqueezeTests(unittest.TestCase):
    def test_only_entry(self):
        def event(a,b):
            return entered(a,b,[90,90],[110,110])
        self.assertTrue(event([89,91],[111,109]))
        self.assertTrue(event([91,91],[111,109]))
        self.assertFalse(event([91,91],[109,109]))
        self.assertFalse(event([91,89],[109,111]))
        self.assertFalse(event([89,90],[111,109]))
        self.assertFalse(event([89,91],[111,111]))

    def test_closed_only(self):
        f = pd.DataFrame({'Close':[110.]+[100.]*20+[130.]},
                         index=pd.date_range('2026-01-01',periods=22))
        f['High']=f.Close+1
        f['Low']=f.Close-1
        self.assertEqual(scan_squeeze(f,'ABC','US','2026-01-22')['date'],'2026-01-21')
        self.assertIsNone(scan_squeeze(f,'ABC','US','2026-01-23'))

    def test_delivery(self):
        r=dict(ticker='ABC',market='US',date='2026-01-21')
        data=dict(timeframe='1D',version=VERSION,squeeze_on=[r,r])
        sent={}; out=[]
        def run(day,deliver):
            notify_squeeze(data,sent,datetime(2026,1,day,tzinfo=timezone.utc),
                           {'US':'US'},deliver,lambda:None)
        run(23,out.append)
        self.assertFalse(out)
        with self.assertRaises(RuntimeError):
            run(22,lambda msg: (_ for _ in ()).throw(RuntimeError()))
        self.assertFalse(sent)
        run(22,out.append)
        run(22,out.append)
        self.assertEqual(len(out),1)
        self.assertEqual(out[0].count('ABC'),1)
