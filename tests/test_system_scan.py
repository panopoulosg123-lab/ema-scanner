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

    def test_digest_priority_and_resume(self):
        now = datetime(2026, 1, 2, tzinfo=timezone.utc)
        d = {
            "updated_at": now.isoformat(),
            "system_active": [
                dict(Ticker=t, Scope="MTF", Text=x, Count=n)
                for t, x, n in (
                    ("AAA", "1W/A", 3),
                    ("ZZZ", "4/4", 4),
                    ("BBB", "1M/B", 2),
                )
            ],
        }
        with TemporaryDirectory() as folder:
            out = []
            sent = {}
            s.digest(d, Path(folder), sent, now, out.append, lambda: None)
            self.assertLess(out[0].index("ZZZ"), out[0].index("BBB"))
            self.assertLess(out[0].index("BBB"), out[0].index("AAA"))
            d["system_active"].pop(0)
            s.digest(d, Path(folder), sent, now, out.append, lambda: None)
            self.assertEqual(len(out), 1)

    def test_sequential_compression_across_routes(self):
        with TemporaryDirectory() as folder:
            for tf in ("H4", "1D", "1W", "1M"):
                route = "H4" if tf == "H4" else "1D"
                file = Path(folder) / (
                    "latest_h4.json" if route == "H4" else "latest.json"
                )
                snap = dict(rows=[], timeframe=route)
                frames = {
                    name: dict(
                        market="Crypto", bars=["2026-01-01"], events=[], length=5
                    )
                    for name in {tf, route}
                }
                s.merge(snap, [dict(system={"X": frames})], file)
                file.write_text(json.dumps(snap))
            self.assertEqual(snap["system_book"]["X"]["1D"]["sequence"], list(c.FRAMES))
            self.assertIn("H4 → 1D → 1W → 1M", snap["system_events"][0]["Text"])

    def test_squeeze_context_uses_original_start(self):
        f = frame()
        f.loc[f.index[200] :, "Close"] = 100
        events = [
            r
            for i, _, rows in s.replay(f, "1D")
            if i > 220
            for r in rows
            if r["Stage"] in ("5", "10", "20")
        ]
        self.assertTrue(events)
        self.assertEqual(len(set(r["CompressionStart"] for r in events[-3:])), 1)
        self.assertEqual(len(set(r["PriorMove"] for r in events[-3:])), 1)

    def test_approved_map(self):
        methods = [
            "EMA MATCH",
            "accumulation_18",
            "bullish_continuation",
            "ema_expansion",
            "wave3_early",
            "macd25_hook",
            "roblox",
            "squeeze_cycle",
            "classic",
            "structure",
            "hidden_continuation",
            "swing",
            "hidden",
            "fractal",
            "FX range",
        ]
        self.assertEqual(len(set(map(s.family, methods))), 15)
        self.assertEqual(s.family("roblox26_hook_before"), s.family("hook"))
        self.assertEqual(s.family("degree_3_start"), s.family("elliott"))
        self.assertEqual(s.family("ema3"), s.family("fractal"))
        for k in ("mtf", "mtf_beta", "combinations", "confluence", "ema_confirmed"):
            self.assertIsNone(s.family(k))

    def test_calendar_replay(self):
        from backtest import confluence_replay

        events = [(1, "X", tf, "1", [("Hook", "LONG", "a")]) for tf in c.FRAMES]
        events += [(i, "X", "1M", str(i), []) for i in range(2, 5)]
        output = list(confluence_replay(events))
        self.assertIn("4/4", output[0]["Text"])
        self.assertNotIn("4/4", output[-1]["Text"])
        self.assertEqual(output[-1]["AsOf"], 4)
        self.assertEqual(len(output), 2)

    def test_partial_coverage(self):
        with TemporaryDirectory() as folder:
            snap = dict(rows=[], timeframe="1D")
            s.merge(
                snap,
                [
                    dict(
                        system={
                            "empty": {},
                            "short": {
                                "1D": dict(
                                    bars=["2026-01-02"],
                                    market="Forex",
                                    length=0,
                                    events=[],
                                )
                            },
                        }
                    )
                ],
                Path(folder) / "latest.json",
            )
            self.assertEqual(snap["system_coverage"], {"1D": 1, "1W": 0, "1M": 0})
            self.assertEqual(snap["system_checked"], 1)
            self.assertEqual(snap["system_errors"][0]["ticker"], "empty")
