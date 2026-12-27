"""Signal adapters for independent daily accounts and shorter intraday samples."""

from pathlib import Path

import numpy as np
import pandas as pd

import ema_synod
import macd_mtf
import official_h4 as h
import opportunity_hook
import v3_signals as v
from research.champion_replay import bars
from research.unified_run import END, KEYS, START, universe, generate
from wave1_macd_research import macd_pivots
from wave3_research import averages

P = Path("../intra")


def squeeze(f):
    close = f.Close
    mid = close.rolling(20).mean()
    width = 2 * close.rolling(20).std(ddof=0)
    center = close.ewm(span=20, adjust=False).mean()
    prev = close.shift()
    tr = pd.concat(
        [f.High - f.Low, (f.High - prev).abs(), (f.Low - prev).abs()], axis=1
    ).max(axis=1)
    seed = tr.iloc[19:].copy()
    seed.iloc[0] = tr.iloc[:20].mean()
    radius = seed.ewm(alpha=1 / 20, adjust=False).mean().reindex(f.index)
    inside = (mid - width > center - radius) & (mid + width < center + radius)
    return np.flatnonzero(inside & ~inside.shift(fill_value=False))


def breakout(f, starts):
    # A new research rule for directionless alerts. First close outside
    # the setup candle within five subsequent bars, no same-bar fills.
    for i in starts:
        for j in range(i + 1, min(i + 6, len(f))):
            if f.Close.iloc[j] > f.High.iloc[i]:
                yield j, 1
                break
            if f.Close.iloc[j] < f.Low.iloc[i]:
                yield j, -1
                break


def intraday(t, m, d):
    f = pd.read_csv(P / f"{t}.4", index_col=0, parse_dates=True)
    if len(f) < 101:
        return
    g = averages(f)
    for i, s in enumerate(opportunity_hook.detect(g)):
        if s and i >= 42:
            yield f.index[i], "H4 Hook", int(s)
    for i, s in breakout(f, squeeze(f)):
        yield f.index[i], "H4 Squeeze", s
    two = pd.read_csv(P / f"{t}.2", index_col=0, parse_dates=True)
    sessions = h.schedule(m, pd.Timestamp(END, tz="UTC")) if m in h.EQUITY else None
    ctx = v.context(d, two, sessions, f.index[-1])
    points = macd_pivots(f)
    for i in range(100, len(f)):
        if i not in points:
            continue
        cut = f.iloc[: i + 1]
        known = {k: a for k, a in points.items() if k <= i}
        for e in v.swings(cut, g, known):
            if e["i"] != i:
                continue
            if e["hidden"]:
                yield f.index[i], "H4 Hidden", e["s"]
            if e["s"] * g.macd.iloc[i] >= 0:
                continue
            for j in range(i, min(i + v.WINDOW + 1, len(f))):
                for name in v.follow(f.iloc[: j + 1], g, e, ctx):
                    yield f.index[j], "H4 " + name, e["s"]
    cl = f.Close.to_numpy()
    known = {}
    for i in range(len(f)):
        if i in points:
            known[i] = points[i]
        if i >= 100:
            for s in (1, -1):
                if v.price_break(cl[: i + 1], known, s) is not None:
                    yield f.index[i], "H4 Swing", s


def mtf(t):
    if not (P / f"{t}.mt4").exists():
        return
    frames = [
        pd.read_csv(P / f"{t}.mt{j}", index_col=0, parse_dates=True) for j in range(5)
    ]
    hist = macd_mtf.macd(frames[3]).h
    for stamp in hist.index[(hist * hist.shift() <= 0)]:
        sliced = [x.loc[:stamp] for x in frames]
        for strict in (True, False):
            hit = macd_mtf.scan(*sliced, require_lower_cross=strict)
            if hit:
                yield (
                    stamp.tz_localize(None),
                    "MTF strict" if strict else "MTF beta",
                    1 if hit["direction"] == "LONG" else -1,
                )


def main():
    source = Path("../pilot-verified/signals.csv")
    saved = (
        pd.read_csv(source, parse_dates=["confirmed_at"]) if source.exists() else None
    )
    rows = []
    for item in universe(False):
        t, m = item["ticker"], item["market"]
        d = bars(t)
        events = (
            saved[saved.asset == t]
            if saved is not None
            else pd.DataFrame(generate(d, t, m), columns=KEYS)
        )
        for r in events.itertuples():
            name = r.strategy
            if name.startswith(("Weekly ", "Hook ")):
                continue
            if name.startswith("Wave3 "):
                name = "Elliott"
            elif name.startswith("Roblox 2.6 ") and not name.startswith(("Roblox 2.6 breakout", "Roblox 2.6 re_breakout")):
                continue
            elif name.startswith("Roblox"):
                name = "Roblox"
            elif name in ["BREAKOUT", "CONFIRMED", "BREAKOUT_HOOK_MA"]:
                name = "Structure"
            elif name != "Classic MACD":
                name = "EMA"
            rows.append([t, name, r.direction, r.confirmed_at])
        g = averages(d)
        for i, s in enumerate(opportunity_hook.detect(g)):
            if s and i >= 42:
                rows.append([t, "Hook", int(s), d.index[i]])
        vals = list(
            zip(
                g[["e8", "e21", "e50", "e200"]].itertuples(index=False, name=None),
                d.Close,
            )
        )
        synods = [
            i for i in range(21, len(vals)) if ema_synod.detect(vals[i - 5 : i + 1])
        ]
        for name, starts in [("Synod", synods), ("Squeeze", squeeze(d))]:
            for i, s in breakout(d, starts):
                rows.append([t, name, s, d.index[i]])
        for stream in (intraday(t, m, d), mtf(t)):
            for stamp, name, s in stream:
                j = d.index.searchsorted(stamp.normalize())
                if j < len(d):
                    rows.append([t, name, s, d.index[j]])
        print(t, len(rows), flush=True)
    data = pd.DataFrame(rows, columns=KEYS).drop_duplicates()
    data[data.confirmed_at >= START].to_csv("../pilot-routes.csv", index=False)


if __name__ == "__main__":
    main()
