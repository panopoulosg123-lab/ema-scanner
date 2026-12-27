"""Daily research only. Run python -m research.unified_run CACHE OUTPUT [--full]."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.unified_cash_ledger import END, HORIZONS, START, simulate

KEYS = ["asset", "strategy", "direction", "confirmed_at"]
PILOT = {
    "US Stocks": 8,
    "US ETFs": 4,
    "Greek Stocks": 2,
    "Crypto": 2,
    "Forex": 2,
    "Commodities": 2,
}


def universe(full):
    items = json.loads(Path("official_universe.json").read_text())
    if len(items) != 1669 or len({i["ticker"] for i in items}) != 1669:
        raise ValueError("Universe changed")
    if full:
        return items
    # Cocoa has no Yahoo history. Use cotton for the pilot only.
    return [
        i
        for group, n in PILOT.items()
        for i in sorted(
            [
                x
                for x in items
                if x["market"] == group
                and (group != "Commodities" or x["ticker"] in ("BZ=F", "CT=F"))
            ],
            key=lambda x: x["ticker"],
        )[:n]
    ]


def generate(f, ticker, group):
    from macd_hook_backtest import hooks
    from macd_mtf import macd
    from research import ema_adapter, roblox_rule
    from structure_reversal import reversals
    from wave3_research import SPANS, averages, structure

    yield from roblox_rule.entries(f, ticker, group, end=END)
    # Keep the original warm-up for unrelated models.
    f = f.loc["2018-01-01":]
    yield from ema_adapter.signals(f, ticker, group)

    def event(i, name, s):
        return {
            "asset": ticker,
            "strategy": name,
            "direction": s,
            "confirmed_at": f.index[i],
        }

    d = averages(f)
    from wave1_macd_research import macd_pivots

    previous = {}
    for i, (kind, j, price) in macd_pivots(f).items():
        if kind in previous:
            k, prior = previous[kind]
            if (
                kind * (price - prior) > 0
                and kind * (d.macd.iloc[j] - d.macd.iloc[k]) < 0
            ):
                yield event(i, "Classic MACD", -kind)
        previous[kind] = (j, price)
    # Label completed weeks by their last trading session. Execution waits
    # until the first open of the following week.
    w = (
        f.resample("W-SUN")
        .agg({"Open": "first", "High": "max", "Low": "min", "Close": "last"})
        .dropna()
    )
    w = w.loc[w.index < pd.Timestamp(END)]
    w.index = f.index[f.index.searchsorted(w.index, side="right") - 1]
    if len(w) >= 50:
        for signal in ema_adapter.signals(w, ticker, group):
            yield dict(signal, strategy="Weekly " + signal["strategy"])
        wd = averages(w)
        for (arm, s), mask in hooks(wd["hist"], wd.macd, wd.atr).items():
            for i in np.flatnonzero(mask):
                yield event(f.index.get_loc(w.index[i]), "Weekly Hook " + arm, s)
    for (arm, s), mask in hooks(d["hist"], d.macd, d.atr).items():
        for i in np.flatnonzero(mask):
            yield event(i, "Hook " + arm, s)
    m = macd(f)
    sma = f.Close.rolling(200).mean()
    for e in reversals(f):
        i = f.index.get_loc(pd.Timestamp(e["date"]))
        s = 1 if e["direction"] == "LONG" else -1
        yield event(i, e["stage"], s)
        if (
            e["stage"] == "BREAKOUT"
            and i >= 2
            and s * m.h.iloc[i - 2] > s * m.h.iloc[i - 1] > 0
            and s * m.h.iloc[i] > s * m.h.iloc[i - 1]
            and s * m.m.iloc[i] > 0
            and min(s * (d[k].iloc[i] - sma.iloc[i]) for k in ("e8", "e21")) > 0
        ):
            yield event(i, "BREAKOUT_HOOK_MA", s)
    # Wave entries before outcome/stop filtering, which depends on future bars.
    for span in SPANS:
        seen = set()
        for i, q in enumerate(structure(f, span)):
            if not q or i < 200:
                continue
            z, a, b, s, _, _, known = q
            c = f.Close.iloc[i]
            if i - known > 15 or s * (c - b[2]) <= 0:
                continue
            x = d.iloc[i]
            conditions = {
                "confirmed": i == known,
                "ema": s * (c - x.e8) > 0
                and s * (x.e8 - d.e8.iloc[i - 1]) > 0
                and s * (x.e8 - x.e21) > 0,
                "break3": s * (c - (x.break_high if s == 1 else x.break_low)) > 0,
                "wave1": s * (c - a[2]) > 0,
            }
            for name, ok in conditions.items():
                key = (z[1], a[1], b[1], name)
                if ok and key not in seen:
                    seen.add(key)
                    yield event(i, f"Wave3 {span} {name}", s)


def history(cache, ticker):
    file = cache / f"{ticker}.csv"
    if file.exists():
        f = pd.read_csv(file, index_col=0, parse_dates=True)
    else:
        import yfinance as yf

        yf.set_tz_cache_location(str(cache / "yf"))
        f = yf.Ticker(ticker).history(
            start="2020-10-04" if ticker == "AAVE-USD" else "2004-01-01",
            end=END,
            auto_adjust=True,
            raise_errors=True,
        )
        f.index = f.index.tz_localize(None).normalize()
    f = f.loc[f.index < END, ["Open", "High", "Low", "Close"]]
    if (
        f.empty
        or not f.index.is_unique
        or not f.index.is_monotonic_increasing
        or not np.isfinite(f.values).all()
        or (f <= 0).any().any()
    ):
        raise ValueError(f"Bad OHLC: {ticker}")
    if not file.exists():
        f.to_csv(file)
    return f


def run(cache, out, full=False, events=None):
    cache.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=False)
    items = universe(full)
    quotes = {}
    signals = []
    rates = {}
    coverage = []
    if events:
        saved = pd.read_csv(events, usecols=KEYS, parse_dates=["confirmed_at"])
        if not set(saved.asset) <= {x["ticker"] for x in items}:
            raise ValueError("Unexpected asset")
        signals.append(saved)
    for item in items:
        t, g = item["ticker"], item["market"]
        f = history(cache, t)
        bars = f[["Open", "Close"]].loc[START:]
        if (
            bars.empty
            or bars.index[-1] < pd.Timestamp(END) - pd.Timedelta(days=7)
            or bars.index.to_series().diff().max() > pd.Timedelta(days=14)
        ):
            raise ValueError(f"Insufficient or stale history: {t}")
        coverage.append(
            {
                "asset": t,
                "market": g,
                "first": bars.index[0],
                "last": bars.index[-1],
                "sessions": len(bars),
                "history_from": f.index[0],
                "monthly_bars": f.Close.resample(pd.offsets.MonthEnd()).last().dropna().loc[:pd.Timestamp(END)-pd.Timedelta(days=1)].size,
            }
        )
        currency = "EUR" if g == "Greek Stocks" else t[3:6] if g == "Forex" else "USD"
        if currency != "EUR":
            if currency not in rates:
                rates[currency] = history(cache, "EUR" + currency + "=X").Close
            # Last completed FX day at both open and close.
            fx = rates[currency].reindex(
                bars.index - pd.Timedelta(days=1),
                method="ffill",
                tolerance=pd.Timedelta(days=6),
            )
            bars = bars.div(fx.to_numpy(), axis=0)
        quotes[t] = bars
        if not events:
            path = cache / f"{t}.daily-v5-r27-mtf.signals.csv"
            if not path.exists():
                pd.DataFrame(generate(f, t, g), columns=KEYS + ["period_end", "timeframe", "RSI14", "RSIRegular", "RSIHidden", "RSIAnchor", "RSIPivot", "RSIPrevious", "RSIReference"]).to_csv(path, index=False)
            signals.append(pd.read_csv(path, parse_dates=["confirmed_at"]))
        print(t, len(bars), flush=True)
    pd.DataFrame(coverage).to_csv(out / "coverage.csv", index=False)
    rows = pd.concat(signals, ignore_index=True).drop_duplicates()
    rows.to_csv(out / "signals.csv", index=False)
    results = []
    for h in HORIZONS:
        summary, curve, trades = simulate(rows, quotes, h)
        if not len(trades):
            raise ValueError("No executed trades")
        curve.to_csv(out / f"equity-{h}.csv", index=False)
        trades.to_csv(out / f"trades-{h}.csv", index=False)
        results.append(summary)
    (out / "summary.json").write_text(json.dumps(results, indent=2))
    print(results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cache", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--full", action="store_true")
    parser.add_argument(
        "--events",
        type=Path,
        help="Complete confirmed daily signal CSV, replaces generation",
    )
    run(**vars(parser.parse_args()))
