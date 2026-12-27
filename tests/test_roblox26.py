import unittest
from unittest.mock import patch
import pandas as pd
import numpy as np
from extra_signals import extensions, notify_extensions
from strategy_settings import EXTRAS, SETTINGS
from research.roblox_rule import Breakout, KEYS, replay, entries, pattern, pivots


class Roblox(unittest.TestCase):
    def test_sma200_tolerance(self):
        from research.roblox_rule import sma200_ok

        for side in (1, -1):
            self.assertTrue(sma200_ok(side, side * -0.102715))
            self.assertTrue(sma200_ok(side, side * -0.15))
            self.assertFalse(sma200_ok(side, side * -0.1501))
            self.assertTrue(sma200_ok(side, side * 0.5))

    def test_attempts(self):
        state = Breakout()
        self.assertEqual(state.step(1, False), ["breakout"])
        self.assertEqual(state.step(1, True), ["confirmed"])
        self.assertFalse(state.step(0, True))
        self.assertEqual(state.step(-1, True), ["false_breakout"])
        self.assertFalse(state.step(-1, True))
        self.assertEqual(state.step(2, True), ["re_breakout", "confirmed"])
        self.assertEqual(state.attempt, 2)

    def test_close_only(self):
        self.assertEqual(pivots(np.abs(np.arange(-5, 6))), {5})
        self.assertFalse(pivots(np.zeros(11)))

    def test_mixed_nonconsecutive(self):
        x = [10, 13, 8, 9, 12, 6]
        m = [-1, 1, -4, -1, 2, -2]
        h = [-2, 1, -1, 0, 1, -3]
        self.assertEqual(pattern([0, 2, 3, 5], [1, 4], x, m, h), (2, 4, 5))
        self.assertIsNone(pattern([2, 5], [1, 4], x, m, h))
        m[4] = 0
        self.assertIsNone(pattern([0, 2, 3, 5], [1, 4], x, m, h))

    def test_parity_and_delivery(self):
        c = 100 * np.exp(np.random.default_rng(1).normal(0, 0.02, 1800).cumsum())
        f = pd.DataFrame(
            dict(Close=c, Open=c, High=c + 1, Low=c - 1),
            index=pd.bdate_range("2018", periods=len(c)),
        )
        events = list(replay(f, "US Stocks"))
        trades = [r for r in entries(f, "T", "US Stocks") if r["timeframe"]=="1D"]
        self.assertEqual({s for i, s, k, d in events if k == "breakout"}, {1, -1})
        self.assertTrue(any(k == "confirmed" for i, s, k, d in events))
        for i, s, k, d in events:
            if k != "breakout":
                continue
            self.assertIn((i, s, k, d), list(replay(f.iloc[: i + 1], "US Stocks")))
            self.assertTrue(
                any(
                    r.get("key") == "roblox"
                    and r["confirmed_at"] == f.index[i]
                    and r["direction"] == s
                    for r in trades
                )
            )
            end = f.index[i] + pd.Timedelta(days=1)
            with patch.dict(
                SETTINGS,
                {
                    **dict.fromkeys(EXTRAS, "off"),
                    **dict.fromkeys(KEYS.values(), "telegram"),
                },
            ):
                rows = extensions(f, "T", "US Stocks", end)
                row = next(r for r in rows if r["Strategy"] == "roblox")
                self.assertEqual(row["Direction"], "LONG" if s == 1 else "SHORT")
                sent, messages = {}, []
                for _ in range(2):
                    notify_extensions(
                        dict(timeframe="1D", extensions=[row]),
                        sent,
                        end.tz_localize("UTC"),
                        messages.append,
                        lambda: None,
                    )
                self.assertEqual(len(messages), 1)
                self.assertIn("προσπάθεια 1η", messages[0])

    def test_rsi_overlay(self):
        from research.roblox_rsi import context, wilder

        idx = pd.date_range("2026-04-01", periods=60)
        values = wilder(pd.Series(range(60), index=idx))
        self.assertAlmostEqual(values[14], 100)
        self.assertTrue(np.isnan(values[13]))
        details = dict(
            Previous="2026-04-16",
            Anchor="2026-04-17",
            Reference="2026-04-18",
            Pivot="2026-04-19",
        )
        values[15:19] = [55, 30, 51, 37]
        for side in (1, -1):
            info = context(values, idx, 30, side, details)
            self.assertEqual(info["RSIRegular"], side == 1)
            self.assertEqual(info["RSIHidden"], side == -1)

    def test_one_message_and_order(self):
        c = 100 * np.exp(np.random.default_rng(1).normal(0, 0.02, 1800).cumsum())
        f = pd.DataFrame(
            dict(Close=c, Open=c, High=c + 1, Low=c - 1),
            index=pd.bdate_range("2018", periods=len(c)),
        )
        trades = [r for r in entries(f, "T", "US Stocks") if r["timeframe"]=="1D"]
        self.assertEqual(
            len(trades), len(set((r["direction"], r["confirmed_at"]) for r in trades))
        )
        for side in (1, -1):
            event = next(
                r for r in trades if r["direction"] == side and r["key"] == "roblox"
            )
            end = event["confirmed_at"] + pd.Timedelta(days=1)
            with patch.dict(
                SETTINGS,
                {
                    **dict.fromkeys(EXTRAS, "off"),
                    "roblox": "telegram",
                    "roblox_rsi": "telegram",
                },
            ):
                rows = extensions(f, "T", "US Stocks", end)
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[1]["RSI14"], event["RSI14"])
                sent, messages = {}, []
                for _ in range(2):
                    notify_extensions(
                        dict(timeframe="1D", extensions=rows),
                        sent,
                        end.tz_localize("UTC"),
                        messages.append,
                        lambda: None,
                    )
                self.assertEqual(len(messages), 1)
                for text in ("RSI(14)", "κανονική", "κρυφή"):
                    self.assertIn(text, messages[0])
