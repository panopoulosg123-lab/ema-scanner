import json
from datetime import datetime, timezone
from tempfile import TemporaryDirectory
from pathlib import Path
import unittest
import numpy as np
import pandas as pd
import confluence as c
import system_scan as s
import squeeze_cycle as sq
import elliott_phases as ew
from backtest import system_replay


def frame(n=420):
    f = pd.DataFrame(index=pd.date_range("2020-01-01", periods=n))
    f["Open"] = f["Close"] = 100 + np.sin(np.arange(n) / 6) * 5
    f["High"] = f.Close + 2
    f["Low"] = f.Close - 2
    return f


class System(unittest.TestCase):
    def test_conflict(self):
        events = [
            ("Hook", "LONG", "a"),
            ("Hook", "LONG", "b"),
            ("EMA", "LONG", "c"),
            ("Forex", "SHORT", "range"),
        ]
        v = c.advance({}, ["1"], events)
        view = c.assess({"1D": dict(votes=v, bars=["1"])})
        text = c.describe(view)
        self.assertIn("LONG 2 ⚠️ Σύγκρουση", text)
        self.assertIn("Forex (range)", text)
        self.assertIn("ίδιο κερί", text)
        v = c.advance(v, ["1"], [("Hook", "SHORT", "h")])
        self.assertEqual(len(c.assess({"1D": dict(votes=v, bars=["1"])})["LONG"]), 1)
        self.assertFalse(c.advance(v, list("234567890X"), []))

    def test_renew_and_cancel(self):
        old = c.advance({}, ["1"], [("Squeeze", "LONG", "Confirmed")])
        b = c.advance(old, ["1", "2"], [("Squeeze", "LONG", "Confirmed")])
        self.assertEqual(b["Squeeze"]["date"], "2")
        self.assertFalse(
            c.advance(
                b, ["2", "3"], [s.vote("squeeze_cycle", "LONG", "False Breakout")]
            )
        )
        self.assertIsNone(s.vote("squeeze_cycle", "LONG", "Release"))
        self.assertIsNone(s.vote("Squeeze · διάσπαση", "LONG"))
        v = c.advance({}, ["1"], [s.vote("roblox26_false_breakout", "SHORT")])
        self.assertTrue(
            c.advance(v, ["1", "2"], [s.vote("roblox26_watch", "LONG")])["ROBLOX"][
                "blocked"
            ]
        )
        self.assertEqual(
            c.advance(v, ["1", "2"], [s.vote("roblox26_re_breakout", "LONG")])[
                "ROBLOX"
            ]["sides"],
            ["LONG"],
        )

    def test_frames(self):
        v = c.advance({}, ["1"], [("Elliott", "LONG", "a")])
        states = {tf: dict(votes=v, bars=["1"]) for tf in c.FRAMES}
        self.assertIn("4/4", c.describe(c.assess(states, True), True))
        for tf, n in c.FRAMES.items():
            states[tf]["bars"] = list(range(n))
            self.assertNotIn(tf + "/Elliott", c.assess(states, True)["LONG"])

    def test_cycle(self):
        x = [10] * 20 + [12, 12, 10, 12, 12] + [10] * 5 + [9, 9]
        r = list(sq.replay(x, [True] * 20 + [False] * 5 + [True] * 5 + [False] * 2))
        self.assertEqual(
            [e[0] for _, events, _ in r for e in events],
            [
                "5",
                "10",
                "20",
                "Release",
                "Confirmed",
                "False Breakout",
                "5",
                "Release",
                "Confirmed",
            ],
        )
        self.assertEqual(r[-1][1][0][1], "SHORT")
        self.assertTrue(r[20][2])
        self.assertFalse(r[24][2])

    def test_elliott(self):
        self.assertEqual(ew.correction(2, 10, 101, 100, 1), (True, True))
        self.assertEqual(ew.correction(-2, 10, 103, 100, -1), (True, True))
        self.assertTrue(ew.impulse([1, 4, 2, 8, 6, 9]))
        self.assertFalse(ew.impulse([1, 4, 2, 8, 3, 9]))
        self.assertFalse(ew.impulse([1, 6, 5, 8, 7, 13]))
        rows = ew.rank(
            [dict(valid=True, evidence=dict.fromkeys(ew.WEIGHTS, n)) for n in (0, 1)]
        )
        self.assertEqual([r["score"] for r in rows], [100, 0])

    def test_replay_and_snapshot(self):
        f = frame()
        data = s.collect(f, "X", "Crypto", "1D", "2021-02-24")
        self.assertEqual(set(data), {"1D", "1W", "1M"})
        study = list(system_replay(f, "1D"))
        self.assertTrue(study)
        for i in [int(f.index.get_loc(pd.Timestamp(r["Date"]))) for r in study[:5]]:
            live = [
                r
                for _, _, events in s.replay(f.iloc[: i + 1], "1D", True)
                for r in events
            ]
            self.assertEqual(
                sorted(r["Stage"] for r in live),
                sorted(
                    r["Stage"]
                    for r in study
                    if r["Date"] == str(f.index[i].date())
                    and r["Strategy"] != "confluence"
                ),
            )
        with TemporaryDirectory() as folder:
            target = Path(folder) / "latest.json"
            snap = dict(
                rows=[],
                timeframe="1D",
                extensions=[
                    dict(
                        Ticker="X",
                        Date=data["1D"]["bars"][-1],
                        Timeframe="1D",
                        Direction="LONG",
                        Strategy=k,
                    )
                    for k in ("hook_ordinary_cross", "wave3_early")
                ],
            )
            s.merge(snap, [dict(system={"X": data})], target)
            target.write_text(json.dumps(snap, allow_nan=False))
            self.assertTrue(snap["system_active"])
            s.merge(
                snap,
                [dict(system={"X": s.collect(f, "X", "Crypto", "1D", "2021-02-24")})],
                target,
            )
            self.assertEqual(
                len(
                    [r for r in snap["system_events"] if r["Strategy"] == "confluence"]
                ),
                1,
            )

    def test_retries(self):
        now = datetime(2026, 1, 2, tzinfo=timezone.utc)
        d = {
            "system_events": [
                dict(
                    Strategy="confluence",
                    Stage="1D",
                    Direction=side,
                    Date="2026-01-01",
                    Ticker="X",
                    Timeframe="1D",
                    Text="test",
                )
                for side in c.SIDES
            ]
        }
        sent = {}
        saved = []

        def deliver(msg):
            if sent:
                raise IOError()

        with self.assertRaises(IOError):
            s.notify(d, sent, now, deliver, lambda: saved.append(dict(sent)))
        self.assertEqual(len(saved[0]), 1)
        out = []
        for _ in range(2):
            s.notify(d, sent, now, out.append, lambda: None)
        self.assertEqual(len(out), 1)
