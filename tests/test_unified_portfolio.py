import unittest

import pandas as pd

from research.unified_cash_ledger import HORIZONS, simulate


class Portfolio(unittest.TestCase):
    def setUp(self):
        self.days = pd.bdate_range("2022-01-03", periods=62)
        self.prices = {
            str(i): pd.DataFrame({"Open": 100.0, "Close": 100.0}, index=self.days)
            for i in range(20)
        }
        self.s = pd.DataFrame(
            {
                "asset": list(self.prices),
                "strategy": "A",
                "direction": 1,
                "confirmed_at": self.days[0],
            }
        )

    def test_twenty(self):
        for f in self.prices.values():
            f.iloc[2, 1] = 80
            f.iloc[5, 1] = 110
        for h in HORIZONS:
            result, c, t = simulate(self.s, self.prices, h)
            self.assertEqual(len(t), 20)
            self.assertTrue((t.stake == 500).all())
            self.assertTrue((t.exit_time == self.days[h]).all())
            self.assertEqual(c.cash.iloc[1], 0)
            self.assertAlmostEqual(result["max_drawdown_pct"], 20)
            self.assertAlmostEqual(result["final"], 10980 if h == 5 else 9980)

    def test_short_and_open_equity(self):
        self.s.loc[0, "direction"] = -1
        self.s.loc[1, "confirmed_at"] = self.days[1]
        self.prices["0"].iloc[2:] = 120
        result, _c, t = simulate(self.s.head(2), self.prices, 5, fee=0)
        self.assertAlmostEqual(t.stake.iloc[1], 495)
        self.assertAlmostEqual(result["final"], 9900)

    def test_shared_cash(self):
        extra = self.s.assign(strategy="B")
        later = self.s.assign(confirmed_at=self.days[4])
        result, _c, t = simulate(
            pd.concat([self.s, self.s, extra, later]), self.prices, 5
        )
        self.assertEqual(result["rejected"], 20)
        self.assertEqual(len(t), 40)
        self.assertTrue((t.stake == 250).all())

    def test_end_and_missing(self):
        _r, _c, t = simulate(self.s.assign(confirmed_at=self.days[-2]), self.prices, 5)
        self.assertTrue((t.reason == "end").all())
        self.prices["1"].iloc[2, 1] = float("nan")
        with self.assertRaises(ValueError):
            simulate(self.s, self.prices, 5)

    def test_short_gap(self):
        self.s.loc[0, "direction"] = -1
        self.prices["0"].iloc[2:] = 220
        result, curve, trades = simulate(self.s, self.prices, 5, fee=0)
        self.assertAlmostEqual(result["final"], 9400)
        self.assertEqual((trades.reason == "forced").sum(), 1)
        self.assertEqual((trades.reason == "margin").sum(), 1)
        self.assertAlmostEqual(curve.cash.iloc[2], 400)

    def test_one_asset_and_conflicting_orders(self):
        one = self.s.iloc[:1]
        orders = pd.concat(
            [one, one.assign(strategy="B"), one.assign(confirmed_at=self.days[2])]
        )
        _, _, trades = simulate(orders, self.prices, 5, single=True)
        self.assertEqual(len(trades), 1)
        self.assertEqual(trades.stake.iloc[0], 500)
        _, _, trades = simulate(
            pd.concat([orders, one.assign(direction=-1)]), self.prices, 5, single=True
        )
        self.assertEqual(list(trades.entry_time), [self.days[3]])

    def test_native_exit_and_no_reuse_of_same_close(self):
        one = self.s.iloc[:1].assign(strategy="Champions")
        orders = pd.concat([one, one.assign(strategy="EMA", confirmed_at=self.days[6])])
        exits = {("0", self.days[1], 1): (self.days[7], 110, "target")}
        summary, _, trades = simulate(
            orders, self.prices, 5, single=True, fee=0.003, exits=exits
        )
        self.assertEqual(list(trades.exit_time), [self.days[7]])
        self.assertAlmostEqual(summary["final"], 10048.5)

    def test_stop_first_and_adverse_gap(self):
        from research.compare_routes import paper_fill

        f = self.prices["0"].assign(High=120, Low=80)
        f.loc[self.days[1], "Open"] = 100
        row = {
            "entry_date": self.days[1],
            "entry_price": 100,
            "stop": 95,
            "target": 110,
            "plan": "r3_20",
            "status": "closed",
            "exit_date": self.days[1],
            "net_pct": -5.3,
        }
        fx = pd.Series(2.0, index=f.index)
        self.assertEqual(paper_fill(f, row, 1, fx), (self.days[1], 47.5, "stop"))
        f.loc[self.days[1], ["Low", "High"]] = [99, 101]
        f.loc[self.days[2], "Open"] = 90
        row.update(exit_date=self.days[2], net_pct=-10.3)
        self.assertEqual(paper_fill(f, row, 1, fx), (self.days[2], 45, "stop"))
