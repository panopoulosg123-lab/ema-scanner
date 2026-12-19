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
