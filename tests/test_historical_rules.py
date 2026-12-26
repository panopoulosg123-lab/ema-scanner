"""Regression cases for dashboard-only rules and previous configuration defaults."""

import unittest
from unittest.mock import patch
import numpy as np
import pandas as pd
import historical_rules as hr
from strategy_settings import SETTINGS, EXTRAS
from scanner_version import VERSION, READABLE_VERSIONS


class Profiles(unittest.TestCase):
    def setUp(self):
        idx = pd.date_range("2023-01-01", periods=800)
        c = 90 + np.sin(np.arange(len(idx)) / 5)
        self.f = pd.DataFrame(dict(Close=c, Open=c, High=c + 1, Low=c - 1), index=idx)

    def test_thresholds(self):
        self.assertEqual(
            [hr.proximity(x) for x in [0.10, 0.11, 0.15, 0.16]],
            ["MATCH", "NEAR", "NEAR", "OUT"],
        )
        self.assertEqual(hr.proximity(0.5, 0.4, 0.6), "NEAR")

    def test_direction_without_standalone_cross(self):
        for last, sign in [(101, "LONG"), (99, "SHORT")]:
            row = hr.profile(pd.Series([100.0] * 49 + [last]), "1D · 1y")
            self.assertNotIn("Cross", row)
            self.assertEqual(row["Direction"], sign)
            self.assertAlmostEqual(
                row["Distance"], abs(row["EMA8"] / row["EMA21"] - 1) * 100
            )
        self.assertIsNone(hr.profile(pd.Series([1] * 49), "1D · 1y"))

    def test_closed_only(self):
        end = self.f.index[-10]
        a = hr.scan_daily(self.f, "TEST", "US Stocks", end)
        self.assertEqual(
            a, hr.scan_daily(self.f.loc[self.f.index < end], "TEST", "US Stocks", end)
        )
        self.assertEqual(len(a[0]), 3)
        fri = pd.Timestamp(a[0][-1]["Date"])
        self.assertEqual(fri.dayofweek, 4)
        self.assertLess(fri, end)

    def test_full_hours(self):
        f = self.f.iloc[:205].copy()
        f.index = pd.date_range("2025-01-01", periods=len(f), freq="h", tz="UTC")
        now = f.index[-1]
        self.assertEqual(hr.utc_profile(f, "X", "Crypto", now)[0]["Date"], str(now))
        self.assertEqual(
            hr.utc_profile(f.drop(f.index[-2]), "X", "Crypto", now)[0]["Date"],
            str(now - pd.Timedelta(hours=4)),
        )
        self.assertFalse(hr.utc_profile(f.iloc[6:], "X", "Crypto", now))

    def test_fx_and_structure_routing(self):
        end = self.f.index[-1] + pd.Timedelta(days=1)
        fx = {
            (family, side): pd.Series([True])
            for family in hr.FX
            for side in ["LONG", "SHORT"]
        }
        signals = [
            dict(kind=k, direction="LONG", date=self.f.index[-1]) for k in hr.BETA
        ]
        with (
            patch.object(hr, "scan_wave", return_value=signals),
            patch.object(hr, "fx_indicators", return_value=(None, fx)),
        ):
            self.assertEqual(len(hr.scan_daily(self.f, "X", "Forex", end)[1]), 14)
            self.assertEqual(len(hr.scan_daily(self.f, "X", "US Stocks", end)[1]), 8)
            with patch.dict(
                SETTINGS, ema_original=False, forex_tests=False, structure_beta=False
            ):
                self.assertEqual(hr.scan_daily(self.f, "T", "Forex", end), ([], []))

    def test_preserve_wave3(self):
        self.assertEqual(len([k for k in EXTRAS if k.startswith("wave_")]), 16)
        self.assertIn("elliott-ema-macd-v4.0.0", READABLE_VERSIONS)
        self.assertIn(VERSION, READABLE_VERSIONS)
