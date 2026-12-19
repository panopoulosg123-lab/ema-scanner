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


    def test_h4(self):
        from daily_squeeze import scan_squeeze_h4
        f = pd.DataFrame({'Close':[110.]+[100.]*20+[100.,130.]},
                         index=pd.date_range('2026-01-01',periods=23,freq='4h'))
        f['High']=f.Close+1
        f['Low']=f.Close-1
        def scan(i):
            return scan_squeeze_h4(f,'ABC','US',f.index[i])
        self.assertIsNone(scan(19))
        r=scan(20)
        self.assertEqual(r['date'],'2026-01-04T08:00:00+00:00')
        self.assertIsNone(scan(21))
        self.assertIsNone(scan(22))
        sent={'squeeze-on|1D|ABC|2026-01-04':'prior'}
        out=[]
        for hour in (7,15,9,10):
            notify_squeeze(dict(timeframe='H4',version=VERSION,squeeze_on=[r]),
                           sent,datetime(2026,1,4,hour,tzinfo=timezone.utc),
                           {'US':'US'},out.append,lambda:None)
        self.assertEqual(len(out),1)
        self.assertIn('H4',out[0])
        self.assertIn('08:00 UTC',out[0])
        self.assertEqual(len(sent),2)
