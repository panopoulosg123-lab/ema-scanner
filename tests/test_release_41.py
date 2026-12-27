"""Audit the immutable replay manifest and the published release configuration."""

import csv
from pathlib import Path
import unittest
from strategy_settings import EXTRAS, CHAMPIONS, HOOKS, EMA


class ReleaseManifest(unittest.TestCase):
    def test_examples(self):
        path = Path(__file__).resolve().parents[1] / "releases/v4.1.0-cases.csv"
        with path.open() as f:
            cases = list(csv.DictReader(f))
        hooks = {"hook_" + key for key in HOOKS}
        expected = {
            "1D": {k for k in EXTRAS if not k.startswith(("roblox26_", "wave3_", "degree_", "macd25_"))} | CHAMPIONS | {"ema_breakout", "breakout_hook_ma"},
            "H4": hooks | CHAMPIONS,
            "1W": hooks | {"ema_breakout"} | {"ema_" + key for key in EMA.values()},
        }
        self.assertEqual(len(cases), 72)
        for tf, keys in expected.items():
            self.assertEqual({r["key"] for r in cases if r["frame"] == tf}, keys)
        for r in cases:
            self.assertIn(r["side"], ("LONG", "SHORT"))
            self.assertTrue(r["ticker"] and r["date"])
            if r["key"] in CHAMPIONS:
                self.assertTrue(r["key"].endswith(r["side"]))

    def test_archived_universe(self):
        import json
        from zipfile import ZipFile

        root = Path(__file__).resolve().parents[1]
        with ZipFile(root / "releases/v4.1.0-scan.zip") as archive:
            daily, h4 = [
                json.loads(archive.read(k)) for k in ("latest.json", "latest_h4.json")
            ]
            for d in (daily, h4):
                self.assertEqual(d["version"], "elliott-ema-macd-v4.1.0")
                self.assertEqual(len(d["rows"]) + len(d["errors"]), 1669)
                self.assertEqual(
                    len(
                        {r["Ticker"] for r in d["rows"]}
                        | {r["ticker"] for r in d["errors"]}
                    ),
                    1669,
                )
                self.assertEqual(d["extension_errors"] + d["legacy_errors"], [])
            self.assertEqual(daily["settings"], h4["settings"])

    def test_review_both_frames(self):
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest

        root = Path(__file__).resolve().parents[1]
        with patch("requests.get", side_effect=OSError), patch("requests.post") as send:
            app = AppTest.from_file(str(root / "app.py"), default_timeout=45).run()
            app.toggle[0].set_value(True).run()
            for tf, count in [("1D", 50), ("H4", 10)]:
                app.radio[0].set_value(tf).run()
                self.assertFalse(app.exception, str(app.exception))
                self.assertTrue(
                    any(
                        x.label == "Προβολή στρατηγικών" and len(x.options) == count
                        for x in app.multiselect
                    )
                )
                self.assertEqual(len(app.number_input), 1)
            send.assert_not_called()
