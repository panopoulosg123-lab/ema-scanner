from unittest import TestCase
from unittest.mock import patch
import numpy as np
import pandas as pd
from extra_signals import extensions, notify_extensions
from research.roblox_rule import frames, replay, entries, KEYS
from strategy_settings import EXTRAS, SETTINGS
from telegram_report import section


class Frames(TestCase):
    def series(self, seed, rule):
        c = 100 * np.exp(np.random.default_rng(seed).normal(0, 0.05, 480).cumsum())
        return pd.DataFrame(
            dict(Close=c, Open=c, High=c + 1, Low=c - 1),
            index=pd.date_range("1986", periods=len(c), freq=rule),
        )

    def test_calendar_boundaries(self):
        f = self.series(0, "D")
        before = dict(frames(f, "1986-08-31"))
        after = dict(frames(f, "1986-09-01"))
        for tf in ("1W", "1M"):
            self.assertEqual(len(after[tf]), len(before[tf]) + 1)
            self.assertEqual(after[tf].index[-1], pd.Timestamp("1986-08-31"))
            self.assertEqual(after[tf].Close.iloc[-1], f.Close.loc["1986-08-31"])
            self.assertEqual(
                after[tf].High.iloc[-1],
                f.High.loc[
                    "1986-08-25" if tf == "1W" else "1986-08-01" : "1986-08-31"
                ].max(),
            )

    def test_period_replay_and_delivery(self):
        for tf, seed, rule, side in [
            ("1M", 2, pd.offsets.MonthEnd(), 1),
            ("1W", 0, "W-SUN", -1),
        ]:
            f = self.series(seed, rule)
            events = list(replay(f, "US Stocks", tf))
            i = next(i for i, s, k, d in events if k == "breakout" and s == side)
            self.assertTrue(
                any(j < i and s == side and k == "watch" for j, s, k, d in events)
            )
            end = f.index[i] + pd.Timedelta(days=1)
            orders = [
                r for r in entries(f, "A", "US Stocks", end=end) if r["timeframe"] == tf
            ]
            self.assertEqual(orders[-1]["period_end"], f.index[i])
            self.assertEqual(orders[-1]["direction"], side)
            with patch.dict(
                SETTINGS,
                {
                    **dict.fromkeys(EXTRAS, "off"),
                    **dict.fromkeys(KEYS.values(), "telegram"),
                    "roblox_rsi": "telegram",
                },
            ):
                rows = [
                    r
                    for r in extensions(f, "A", "US Stocks", end)
                    if r["Timeframe"] == tf and r.get("Stage") == "ROBLOX BREAKOUT"
                ]
                self.assertEqual(len(rows), 2)
                self.assertEqual(rows[0]["RSI14"], orders[-1]["RSI14"])
                data = dict(timeframe="1D", rows=[], extensions=rows)
                counts = section(data, "1D")
                self.assertEqual(counts["roblox " + tf], 1)
                sent, messages = {}, []
                for _ in range(2):
                    notify_extensions(
                        data,
                        sent,
                        end.tz_localize("UTC"),
                        messages.append,
                        lambda: None,
                    )
                self.assertEqual(len(messages), 1)
                self.assertIn(tf, messages[0])
                self.assertIn("RSI(14)", messages[0])
                with patch.dict(SETTINGS, {"roblox_" + tf: False}):
                    self.assertFalse(
                        any(
                            r["Timeframe"] == tf
                            for r in extensions(f, "A", "US Stocks", end)
                        )
                    )

    def test_weekend_entry(self):
        f = self.series(0, "W-SUN")
        f.index -= pd.Timedelta(days=2)
        order = next(r for r in entries(f, "A", "US Stocks") if r["timeframe"] == "1W")
        self.assertEqual(order["confirmed_at"].weekday(), 4)
        self.assertEqual(order["period_end"].weekday(), 6)
        self.assertGreater(
            f.index[f.index.get_loc(order["confirmed_at"]) + 1], order["period_end"]
        )
