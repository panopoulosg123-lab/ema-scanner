import unittest
from unittest.mock import patch
import pandas as pd
from scanner_catalog import catalog, frames, visible, observation, setups
from strategy_settings import EXTRAS, SETTINGS
from setup_breakouts import breakouts


class Visibility(unittest.TestCase):
    def test_catalog_includes_quiet_strategies(self):
        keys = {r["Στρατηγική"] for r in catalog()}
        self.assertEqual(keys, set(SETTINGS) - {"classic_telegram"})
        self.assertEqual(len([k for k in EXTRAS if "1D" in frames(k)]), 50)
        self.assertEqual(len([k for k in EXTRAS if "H4" in frames(k)]), 10)

    def test_all_hits_survive(self):
        event = dict(direction="SHORT", date="2026-01-05", price=50)
        rows = [
            observation(dict(ticker="T", market="Crypto"), k, event, k)
            for k in ("mtf", "mtf_beta")
        ]
        self.assertEqual(
            visible(rows, ["Crypto"], "ALL", "Example", {"T": "Example"}), rows
        )
        self.assertFalse(visible(rows, ["Crypto"], "LONG", "", {}))

    def test_neutral_setup(self):
        data = {"squeeze_on": [dict(ticker="T", market="Crypto", date="2026-01-01")]}
        self.assertEqual(list(setups(data))[0]["Direction"], "—")

    @patch("setup_breakouts._scan", side_effect=lambda f, *args: len(f) == 21)
    def test_first_break_only(self, scan):
        f = pd.DataFrame(
            {"Close": [5.0] * 25 + [7.0, 8.0], "High": [6.0] * 27, "Low": [4.0] * 27},
            index=pd.date_range("2026-01-01", periods=27),
        )

        def hits():
            return breakouts(f, "T", "Crypto", "H4")

        self.assertEqual(
            breakouts(f.iloc[:-1], "T", "Crypto", "H4")[0]["Direction"], "LONG"
        )
        self.assertFalse(hits())
        f.iloc[-2, 0] = 5
        self.assertFalse(hits())
        f.iloc[-3, 0] = 3
        self.assertFalse(breakouts(f.iloc[:-1], "T", "Crypto", "H4"))
