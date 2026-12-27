import unittest
from unittest.mock import patch, Mock
import pandas as pd
import numpy as np
from strategy_settings import SETTINGS, EXTRAS, validate, champion
from extra_signals import extensions, h4_extensions, notify_extensions, signals


class Scanner(unittest.TestCase):
    def test_settings(self):
        with self.assertRaises(ValueError):
            validate(dict(SETTINGS, roblox=True))
        with self.assertRaises(ValueError):
            validate(dict(SETTINGS, classic="false"))
        with patch.dict(
            SETTINGS, {"champion_Crypto_LONG": False, "champion_Crypto_SHORT": True}
        ):
            self.assertFalse(champion("Crypto", "LONG"))
            self.assertTrue(champion("Crypto", "SHORT"))

    def test_closed_bar(self):
        c = 100 * np.exp(np.random.default_rng(2).normal(0, 0.02, 1200).cumsum())
        f = pd.DataFrame(
            {"Open": c, "High": c * 1.01, "Low": c * 0.99, "Close": c},
            index=pd.date_range("2020-01-01", periods=len(c)),
        )
        day = next(
            r["confirmed_at"]
            for r in signals(f, "T", "Crypto")
            if "rsi" in r
        )
        end = day + pd.Timedelta(days=1)
        with patch.dict(SETTINGS, dict.fromkeys(EXTRAS, "dashboard")):
            rows = extensions(f, "T", "Crypto", end)
            self.assertEqual(rows, extensions(f.loc[:day], "T", "Crypto", end))
            self.assertIn("roblox_rsi", {r["Strategy"] for r in rows})
            for mirror in (r for r in rows if r["Strategy"] == "roblox_rsi"):
                self.assertIn(dict({k:v for k,v in mirror.items() if k != "Parent"},
                                   Strategy=mirror["Parent"]), rows)
            h4_extensions(f, "T", "Crypto")
        with patch.dict(SETTINGS, dict.fromkeys(EXTRAS, "off")):
            self.assertEqual(extensions(f, "T", "Crypto", end), [])

    def test_receipts(self):
        data = dict(
            timeframe="1D",
            extensions=[
                dict(
                    Strategy=k,
                    Timeframe="1D",
                    Ticker="T",
                    Direction="LONG",
                    Date="2026-06-18",
                )
                for k in ("roblox", "roblox_rsi")
            ],
        )
        send = Mock()
        save = Mock()
        sent = {}

        def run(day=19):
            notify_extensions(
                data, sent, pd.Timestamp(f"2026-06-{day}", tz="UTC"), send, save
            )

        with patch.dict(SETTINGS, roblox="dashboard", roblox_rsi="off"):
            run()
            send.assert_not_called()
        with patch.dict(SETTINGS, roblox="telegram", roblox_rsi="telegram"):
            run(20)
            send.assert_not_called()
            send.side_effect = OSError
            with self.assertRaises(OSError):
                run()
            self.assertFalse(sent)
            send.side_effect = None
            run()
            run()
            self.assertEqual(send.call_count, 3)
            self.assertEqual(len(sent), 2)
            self.assertEqual(save.call_count, 2)
