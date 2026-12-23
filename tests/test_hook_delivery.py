"""Offline regression tests. No real Telegram credentials or network calls."""
import json
import os
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import telegram_alerts as daily
import telegram_h4 as h4
from scanner_version import VERSION, ELLIOTT_ID, HOOK_ID
from telegram_hooks import notify

NOW = datetime(2026, 12, 14, 5, 7, tzinfo=timezone.utc)  # Monday

def hook(tf='1D', raw='2026-12-13', ticker='TEST', side='LONG'):
    return dict(Timeframe=tf, Date=raw, Ticker=ticker, Direction=side, Market='Crypto', Close=100.25)

def snap(tf, *hooks):
    return dict(timeframe=tf, version=VERSION, updated_at=NOW.isoformat(),
                rows=[], opportunities=list(hooks), successful=1, total=1)

class Delivery(unittest.TestCase):
    def setUp(self):
        self.sent={}
        self.messages=[]
        self.saves=[]
    def run_batch(self, snapshot, route='1D', deliver=None):
        notify(snapshot,route,self.sent,NOW,daily.MARKETS,deliver or self.messages.append,
               lambda:self.saves.append(dict(self.sent)))

    def test_independent_and_replay(self):
        s=snap('1D',hook(),hook(),hook('1W',side='SHORT'))
        self.run_batch(s)
        self.run_batch(s)
        self.assertEqual(len(self.messages),2)
        self.assertEqual(len(self.sent),2)
        self.assertIn('1D',self.messages[0])
        self.assertIn('SHORT',self.messages[1])
        self.assertIn('1W',self.messages[1])

    def test_time_bounds(self):
        self.run_batch(snap('1D',hook('1W','2026-12-06'),hook('1D','2026-12-14'),hook('1D','2026-12-11')))
        self.assertFalse(self.messages)
        self.run_batch(snap('H4',*[hook('H4',s) for s in (
            '2026-12-14 04:00:00','2026-12-14T04:00:00+00:00','2026-12-13 22:00:00','2026-12-14 08:00:00')]),'H4')
        self.assertEqual(len(self.sent),1)
        self.assertIn('04:00 UTC',self.messages[0])

    def test_no_ack_when_rejected(self):
        def fail(_):raise RuntimeError('failed')
        with self.assertRaises(RuntimeError):self.run_batch(snap('1D',hook()),deliver=fail)
        self.assertFalse(self.sent)
        self.assertFalse(self.saves)

    def test_invalid_snapshots(self):
        for s in (snap('H4'),dict(snap('1D'),version='legacy'),snap('1D',hook('H4')),
                  dict(snap('1D'),updated_at=(NOW-timedelta(days=2)).isoformat()),
                  snap('1D',dict(hook(),Close=float('nan')))):
            with self.assertRaises(ValueError):self.run_batch(s)
        self.assertFalse(self.messages)

    def test_chunking(self):
        s=snap('1D',*[hook(ticker='TEST'+str(i)) for i in range(140)])
        self.run_batch(s)
        self.assertGreater(len(self.messages),1)
        self.assertEqual(len(self.sent),140)
        self.assertTrue(all(len(m.encode('utf-16-le'))//2<=4096 for m in self.messages))

    @patch.object(daily, 'notify_daily_structure', new=lambda *args: None)
    def test_full_delivery_with_existing_elliott_keys(self):
        class Clock(datetime):
            @classmethod
            def now(cls,tz=None):return NOW
        for mod,tf,field,raw in ((daily,'1D','SNAPSHOT','2026-12-13'),(h4,'H4','SNAP','2026-12-14T04:00:00+00:00')):
            with TemporaryDirectory() as td:
                state=Path(td)/'state.json'
                source=Path(td)/'snapshot.json'
                data=snap(tf,hook(tf,raw))
                data['rows']=[dict(Version=VERSION,Timeframe=tf,Ticker='TEST',Date=raw,
                                   Signal=dict(direction='LONG',status='pending_next_open',date=raw))]
                key=f'{ELLIOTT_ID}|TEST|{tf}|{raw}|LONG'
                state.write_text(json.dumps({'sent':{key:raw,mod.ACTIVATED:NOW.isoformat()}}))
                source.write_text(json.dumps(data))
                with patch.dict(os.environ,TELEGRAM_BOT_TOKEN='fake',TELEGRAM_CHAT_ID='fake'), patch.object(mod,'datetime',Clock), patch.object(mod,'STATE',state), patch.object(mod,field,source),patch.object(mod,'send') as send:
                    mod.main()
                    mod.main()
                    self.assertEqual(send.call_count,1)
                    self.assertIn('MACD Hook',send.call_args.args[0])
                    saved=json.loads(state.read_text())['sent']
                    self.assertIn(key,saved)
                    self.assertEqual(sum(k.startswith(HOOK_ID) for k in saved),1)
