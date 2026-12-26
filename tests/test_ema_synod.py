import unittest
from datetime import datetime, timezone
from ema_synod import detect, notify_synods, VERSION

far = (104, 100, 95, 90)
a = (100.3, 100.2, 100.1, 100)
b = (100.2, 100.3, 100.1, 100)
c = (100.1, 100.3, 100.2, 100)


def signals(*rows):
    return [r['size'] for r in detect([(row, 100) for row in rows])]


class SynodTests(unittest.TestCase):
    def test_entries(self):
        pair = (101, 100, 95, 90)
        triple = (101, 100, 100.1, 90)
        self.assertEqual(signals(far, pair), [2])
        self.assertEqual(signals(pair, triple), [3])
        self.assertEqual(signals(triple, a), [4])
        self.assertEqual(signals(far, a), [2,3,4])
        self.assertEqual(signals(a,a), [])
        self.assertEqual(signals(far,(99,100,120,125)), [2])

    def test_mixed(self):
        self.assertEqual(signals(a,b,a,b,a), [])
        self.assertEqual(signals(a,c), [])
        self.assertEqual(signals(a,b,c), [0])
        self.assertEqual(signals(a,b,c,a), [])
        self.assertEqual(signals(a,b,b,b,b,c), [])
        self.assertEqual(signals(a,b,b,b,c), [0])

    def test_delivery(self):
        rows = [dict(size=n,ticker='ABC',market='US',date='2026-12-18',
                     gap=.5,bias='Μικτή',flips=2 if not n else 0) for n in (0,2,3,4)]
        data = dict(version=VERSION,timeframe='1D',ema_synods=rows)
        sent = {}
        messages = []
        def run(day, deliver):
            notify_synods(data,sent,datetime(2026,12,day,tzinfo=timezone.utc),
                          {'US':'US'},deliver,lambda:None)
        run(20,messages.append)
        self.assertFalse(messages)
        with self.assertRaises(RuntimeError):
            run(19,lambda msg: (_ for _ in ()).throw(RuntimeError()))
        self.assertFalse(sent)
        run(19,messages.append)
        run(19,messages.append)
        self.assertEqual(len(messages),4)
        self.assertIn('Μικτή',messages[0])
        self.assertEqual(len(sent),4)

    def test_motion_and_price(self):
        from ema_synod import pair_motion, price_position
        for old,new,expected in [(-2,-1,"Ανοδική σύγκλιση"),(2,1,"Καθοδική σύγκλιση"),
                                 (-2,1,"Ανοδική διασταύρωση"),(2,-1,"Καθοδική διασταύρωση"),
                                 (1,0,"Ταύτιση"),(1,2,"Απομάκρυνση"),(1,1,"Σταθερή απόσταση")]:
            self.assertEqual(pair_motion((10+old,10),(10+new,10)),expected)
        self.assertEqual(price_position(10,[9,10,11,float('nan')]),
                         'πάνω από EMA8 · κάτω από EMA50 · ίσο με EMA21')

    def test_context_delivery(self):
        from ema_synod import scan_daily
        from scanner_catalog import setups
        import pandas as pd
        f = pd.DataFrame({'Close':[100.]*200+[90.,100.],'High':101.,'Low':89.},
                         index=pd.date_range(end='2026-12-18',periods=202))
        rows = scan_daily(f,'ABC','US','2026-12-19')
        self.assertEqual(rows[0]['motion'],'Ανοδική σύγκλιση')
        data = dict(version=VERSION,timeframe='1D',ema_synods=rows)
        self.assertEqual(next(setups(data))['Θέση κλεισίματος'],rows[0]['position'])
        messages=[]
        notify_synods(data,{},datetime(2026,12,19,tzinfo=timezone.utc),
                      {'US':'US'},messages.append,lambda:None)
        self.assertIn('8/21: Ανοδική σύγκλιση',messages[0])
        self.assertIn('Κλείσιμο 100 πάνω από EMA8/21/50/200',messages[0])
