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
        old = (97,99,101,110)
        new = (99.5,100,100.3,90)
        self.assertEqual(signals(old,new), [3])
        self.assertEqual(signals((97,99,100.2),new), [])  # SMA rises
        self.assertEqual(signals((97,99,100.3),new), [])  # flat SMA
        self.assertEqual(signals((98.8,99,101),new), [])  # widening EMAs
        self.assertEqual(signals((99.5,99.8,101),new), [])  # flat EMA8
        self.assertEqual(signals((97,99,95),(99.5,100,99.4)), [])  # wrong side
        self.assertEqual(signals(old,new,(99.7,100.1,100.2,90)), [])
        for close in (30, 99.8, 200):
            events = detect([(old,200),(new,close)])
            self.assertEqual([r['bias'] for r in events], ['SHORT'])
        mirror = lambda row: tuple(200-x for x in row)
        self.assertEqual([r['bias'] for r in detect([(mirror(old),80),(mirror(new),150)])],
                         ['LONG'])
        self.assertEqual(signals(old,(100.1,100,100.3,90)), [])
        self.assertEqual(signals(old,(100,100,100.3,90)), [])
        self.assertEqual(signals(old,(99.5,100,99.8,90)), [])
        self.assertEqual(signals(old,(99.5,100,105,90)), [])
        self.assertEqual(signals(old,(98.3,98.8,99,90)), [])
        self.assertEqual(signals(old,(98,100,100.3,90)), [])

    def test_sma(self):
        import pandas as pd
        from daily_context import indicators
        from wave3_research import averages
        f = pd.DataFrame(dict(Close=[100.]*200+[200.],High=201.,Low=90.))
        for n, expected in [(50,102.), (200,100.5)]:
            for series in (averages(f)[f'e{n}'], indicators(f)[f'SMA{n}']):
                self.assertTrue(series.iloc[:n-1].isna().all())
                self.assertEqual(series.iloc[-1], expected)

    def test_mixed(self):
        self.assertEqual(signals(a,b,a,b,a), [])
        self.assertEqual(signals(a,c), [])
        self.assertEqual(signals(a,b,c), [])
        self.assertEqual(signals(a,b,c,a), [])
        self.assertEqual(signals(a,b,b,b,b,c), [])
        self.assertEqual(signals(a,b,b,b,c), [])

    def test_delivery(self):
        rows = [dict(size=n,ticker='ABC',market='US',date='2026-12-18',
                     gap=.5,bias='LONG',flips=2 if not n else 0) for n in (0,2,3,4)]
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
        self.assertEqual(len(messages),1)
        self.assertFalse(any(k.startswith('synod-0') for k in sent))
        self.assertEqual(len(sent),1)

    def test_motion_and_price(self):
        from ema_synod import pair_motion, price_position
        for old,new,expected in [(-2,-1,"Ανοδική σύγκλιση"),(2,1,"Καθοδική σύγκλιση"),
                                 (-2,1,"Ανοδική διασταύρωση"),(2,-1,"Καθοδική διασταύρωση"),
                                 (1,0,"Ταύτιση"),(1,2,"Απομάκρυνση"),(1,1,"Σταθερή απόσταση")]:
            self.assertEqual(pair_motion((10+old,10),(10+new,10)),expected)
        self.assertEqual(price_position(10,[9,10,11,float('nan')]),
                         'πάνω από EMA8 · κάτω από SMA50 · ίσο με EMA21')

    def test_context_delivery(self):
        from ema_synod import scan_daily
        from scanner_catalog import setups
        import pandas as pd
        f = pd.DataFrame({'Close':[100.]*151+[101.]+[100.]*48+[94.,100.],'High':101.,'Low':89.},
                         index=pd.date_range(end='2026-12-18',periods=202))
        rows = scan_daily(f,'ABC','US','2026-12-19')
        self.assertEqual(rows[0]['motion'],'Ανοδική σύγκλιση')
        data = dict(version=VERSION,timeframe='1D',ema_synods=rows)
        self.assertEqual(next(setups(data))['Θέση κλεισίματος'],rows[0]['position'])
        messages=[]
        notify_synods(data,{},datetime(2026,12,19,tzinfo=timezone.utc),
                      {'US':'US'},messages.append,lambda:None)
        self.assertIn('8/21: Ανοδική σύγκλιση',messages[0])
        self.assertIn('Κλείσιμο 100 πάνω από EMA8/21 και SMA50/200',messages[0])

    def test_tangled(self):
        from telegram_report import section
        from scanner_catalog import setups
        from extra_signals import supplemental
        x,y,z = (100,100.1,100.2),(100.1,100,100.2),(100.2,100,100.1)
        def events(rows):
            return detect([(row, 100) for row in rows])
        rows = [x]*9+[y,z]
        self.assertFalse(events(rows[1:]))
        self.assertFalse(events([x]*9+[y,x]))
        self.assertFalse(events([x]*10+[z]))
        self.assertFalse(events([(98,100,100)]+rows[1:]))
        self.assertFalse(events(rows+[x]))
        event, = events(rows)
        self.assertEqual((event['flips'],event['bias']), (2,'NEUTRAL'))
        event.update(ticker='ABC',market='US',date='2026-12-18')
        data=dict(timeframe='1D',version=VERSION,ema_synods=[event],rows=[],
                  profiles=[dict(Timeframe='1D · 1y',Distance=0.11)])
        self.assertEqual(list(supplemental(data)),[])
        self.assertEqual(section(data,'1D')['synod_tangled'],1)
        self.assertEqual(next(setups(data))['Strategy'],'EMA Synod Tangled')
        messages,sent=[],{}
        for _ in range(2):
            notify_synods(data,sent,datetime(2026,12,19,tzinfo=timezone.utc),
                          {'US':'US'},messages.append,lambda:None)
        self.assertEqual(len(messages),1)
        self.assertIn('NEUTRAL',messages[0])
        self.assertIn('2/4',messages[0])
