import json
import unittest
from datetime import datetime, timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from io import BytesIO

from extra_signals import notify_extensions
from telegram_groups import deliver_groups
from telegram_report import report
from strategy_settings import EXTRAS, SETTINGS
from telegram_alerts import send

NOW = datetime(2026, 12, 14, 5, tzinfo=timezone.utc)


class DeliveryTests(unittest.TestCase):
    def test_routes(self):
        keys = {k for k in EXTRAS if SETTINGS[k]=="telegram"}
        self.assertEqual(keys, EXTRAS-{"ema_warning","ema_confirmed"})
        self.assertTrue(SETTINGS["classic_telegram"])
        base = dict(Ticker="AA", Date="2026-12-13", Direction="LONG", Timeframe="1D")
        rows = [dict(base, Strategy=k) for k in EXTRAS]
        data = dict(timeframe="1D", extensions=rows + [
            dict(base, Strategy="ema_expansion", Timeframe="1W"),
            dict(base, Strategy="roblox", Direction="SHORT"),
            dict(base, Strategy="roblox", Ticker="BB")],
            legacy_hits=[dict(base,Strategy="FX range")],
            setup_breakouts=[dict(base,Strategy="Squeeze · διάσπαση")])
        messages, sent = [], {}
        for _ in range(2):
            notify_extensions(data,sent,NOW,messages.append,lambda:None)
        self.assertEqual(len(sent),33)
        self.assertEqual(len(messages),32)
        self.assertTrue(any("AA\nBB" in m for m in messages))
        h4 = dict(timeframe="H4", extensions=[dict(base, Strategy=k, Timeframe="H4",
                  Date="2026-12-14 04:00:00") for k in keys if k.startswith("hook_")])
        notify_extensions(h4,sent,NOW,messages.append,lambda:None)
        self.assertEqual(len(sent),40)

    def test_chunk_failure(self):
        entries = [("LONG", str(i), "🟢"*120) for i in range(100)]
        sent, messages = {}, []
        def fail_second(text):
            if messages:
                raise RuntimeError()
            messages.append(text)
        with self.assertRaises(RuntimeError):
            deliver_groups(entries,sent,NOW,fail_second,lambda:None)
        self.assertTrue(0 < len(sent) < 100)
        deliver_groups(entries,sent,NOW,messages.append,lambda:None)
        self.assertEqual(len(sent),100)
        self.assertEqual(sum(m.count("🟢") for m in messages),12000)
        self.assertTrue(all(len(m.encode("utf-16-le"))<=8192 for m in messages))

    def test_daily(self):
        snap = dict(updated_at=NOW.isoformat(), rows=[], batch_total=10, batch_successful=9)
        sent, messages = {}, []
        with TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path/"latest_h4.json").write_text(json.dumps(snap))
            with self.assertRaises(OSError):
                report(snap,sent,NOW,Mock(side_effect=OSError),lambda:None,path)
            self.assertFalse(sent)
            for _ in range(2):
                report(snap,sent,NOW,messages.append,lambda:None,path)
        self.assertEqual(len(messages),1)
        self.assertIn("roblox  0",messages[0])
        self.assertIn("μερική κάλυψη",messages[0])
        self.assertIn("mtf • χωρίς δεδομένα",messages[0])
        self.assertNotIn("ema_warning",messages[0])

    @patch("telegram_alerts._last_send",None)
    @patch("telegram_alerts.time.sleep")
    @patch("telegram_alerts.urlopen")
    def test_rate_limit(self, request, sleep):
        request.side_effect = [HTTPError("",429,"",{},BytesIO(b'{"parameters":{"retry_after":5}}')),
                               BytesIO(b'{"ok":true}')]
        send("test","fake","fake")
        sleep.assert_called_once_with(6)
