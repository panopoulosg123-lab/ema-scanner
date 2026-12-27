"""ROBLOX 2.6. Chronological replay using completed sessions only."""

from dataclasses import dataclass
import numpy as np
import pandas as pd
import hook25
from ema_synod import candidate
from research.roblox_rsi import wilder, context

STAGES = "watch sell_zone buy_zone divergence structure first_warning final_warning breakout confirmed false_breakout re_breakout hook_before hook_after".split()
KEYS = {s: "roblox" if s == "breakout" else "roblox26_" + s for s in STAGES}
LABELS = {v: "ROBLOX " + k.replace("_", " ").upper() for k, v in KEYS.items()}


SMA200_LIMIT_PCT = 0.15


def sma200_ok(side, slope_pct):
    return side * slope_pct >= -SMA200_LIMIT_PCT - 1e-12


def oscillator(c):
    m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    return m, m - m.ewm(span=9, adjust=False).mean()


def weekly(c, crypto):
    w = c.resample("W-SUN" if crypto else "W-FRI").last().dropna()
    return cycle_crosses(w, c.index)


def cycle_crosses(w, sessions):
    m, h = oscillator(w)
    result = {}
    for t in w.index[
        ((h > 0) & (h.shift() <= 0) & (m < 0)) | ((h < 0) & (h.shift() >= 0) & (m > 0))
    ]:
        # Holiday: only know the week has closed on the next available bar.
        i = sessions.searchsorted(t)
        if i < len(sessions):
            result[i] = 1 if h[t] > 0 else -1
    return result


def pivots(x):
    windows = np.lib.stride_tricks.sliding_window_view(x, 11)
    j = windows[:, 5]
    return set(
        np.flatnonzero((j < windows[:, :5].min(1)) & (j < windows[:, 6:].min(1))) + 5
    )


def pattern(lows, highs, x, m, h):
    """Signed coordinates. Select lowest eligible anchor and highest intervening resistance."""
    b = lows[-1]
    if m[b] >= 0:
        return

    def regular(a, b):
        return x[a] > x[b] and (m[a] < m[b] or h[a] < h[b])

    # Two distinct price legs, including nonadjacent pairs, ending at b.
    if not any(
        regular(a, b) and any(regular(k, a) for k in lows if k < a) for a in lows[:-1]
    ):
        return
    for a in sorted(lows[:-1], key=x.__getitem__):
        if not (x[b] < x[a] and m[a] < m[b]):
            continue
        middle = [p for p in highs if a < p < b]
        prior = [p for p in highs if p < a]
        if not middle or not prior:
            continue
        p = max(middle, key=x.__getitem__)
        q = prior[-1]
        if m[p] > 0 and x[p] < x[q] and m[p] > m[q]:
            return a, p, b


@dataclass
class Breakout:
    attempt: int = 0
    above: bool = False
    confirmed: bool = False

    def step(self, delta, ready):
        events = []
        if delta < 0 and self.above:
            self.above = self.confirmed = False
            events.append("false_breakout")
        elif delta > 0:
            if not self.above:
                self.attempt += 1
                self.above = True
                events.append("breakout" if self.attempt == 1 else "re_breakout")
            if ready and not self.confirmed:
                self.confirmed = True
                events.append("confirmed")
        return events


def replay(f, group, tf="1D"):
    c = f.Close
    if len(c) < 11:
        return
    if not c.index.is_unique or not c.index.is_monotonic_increasing:
        raise ValueError("Unsorted sessions")
    weeks = weekly(c, group == "Crypto") if tf == "1D" else cycle_crosses(c, c.index)
    line, hist = oscillator(c)
    ma = pd.concat(
        [c.ewm(span=n, adjust=False).mean() for n in (8, 21)]
        + [c.rolling(n).mean() for n in (50, 200)],
        axis=1,
    )
    slope = ma.pct_change(10, fill_method=None).to_numpy() * 10
    averages = ma.to_numpy()
    hooks = {(i, s) for i, s, key in hook25.events(f) if key == hook25.HOOK}
    # A weekly cross above zero starts a decline, the opposite starts a rise.
    starts = {}
    periods = []
    for i, side in weeks.items():
        if side in starts:
            start = starts.pop(side)
            if c.index[i] >= c.index[start] + pd.DateOffset(months=3):
                periods.append((start, i, side))
        starts.setdefault(-side, i)
    for side in (1, -1):
        x, m, h = (s.to_numpy() * side for s in (c, line, hist))
        lows, highs = pivots(x), pivots(-x)
        cross = set(np.flatnonzero((h[1:] > 0) & (h[:-1] <= 0)) + 1)
        # Zones during the original trend, independently of a later reversal.
        zone = False
        start = None
        for i in range(1, len(c)):
            if weeks.get(i) == -side:
                start, zone = None, False
            if weeks.get(i) == side and start is None:
                start = c.index[i] + pd.DateOffset(months=3)
            if start is None or c.index[i] < start:
                continue
            u, v, w, _ = side * averages[i]
            hit = (
                u > v > w
                and side * (averages[i, 2] - averages[i - 1, 2]) > 0
                and candidate(averages[i - 1], averages[i])
            )
            if hit and not zone:
                yield i, side, "buy_zone" if side == 1 else "sell_zone", {}
            zone = bool(hit)
        cycles = [(a, b) for a, b, s in periods if s == side]
        for n, (start, watch) in enumerate(cycles):
            stop = cycles[n + 1][1] if n + 1 < len(cycles) else len(c)
            yield watch, side, "watch", {}
            ls, hs = [], []
            active = None
            first = reverse = None
            run = 0
            for i in range(start, stop):
                u, v, w, z = side * averages[i]
                aligned = u > v > w
                trend = side * slope[i, 2]
                if (
                    i >= watch
                    and first is None
                    and aligned
                    and x[i] > u
                    and trend >= -0.1
                ):
                    first = i
                    yield i, side, "first_warning", {}
                if first is not None and reverse is None and u < v < w:
                    reverse = i
                run = run + 1 if aligned and reverse is not None else 0
                j = i - 5
                if j >= start and j in highs:
                    hs.append(j)
                if j >= start and j in lows:
                    ls.append(j)
                if i < watch:
                    continue
                if (
                    ls
                    and (i == watch or j in lows)
                    and (active is None or x[ls[-1]] <= x[active[2]])
                ):
                    active = pattern(ls, hs, x, m, h)
                    if active:
                        a, p, b = active
                        level = x[p]
                        details = dict(
                            Level=float(side * level),
                            Previous=str(c.index[max(k for k in hs if k < a)].date()),
                            Anchor=str(c.index[a].date()),
                            Reference=str(c.index[p].date()),
                            Pivot=str(c.index[b].date()),
                        )
                        yield i, side, "divergence", details
                        state = Breakout()
                        structure = False
                        turned = any(b <= k <= i for k in cross)
                if not active:
                    continue
                turned |= i in cross
                if (
                    not structure
                    and turned
                    and len(ls) >= 3
                    and ls[-3] >= b
                    and x[ls[-3]] < x[ls[-2]] < x[ls[-1]]
                ):
                    structure = True
                    yield i, side, "structure", details
                if run == 2 and not state.attempt:
                    old = min(
                        (v for v in side * slope[start:first, 2] if np.isfinite(v)),
                        default=np.nan,
                    )
                    recent = min(side * slope[reverse:i, 2])

                    def gap(k):
                        return abs(averages[k, 2] / averages[k, 3] - 1)

                    if (
                        old < 0
                        and recent >= old * 0.5
                        and gap(first) > 0
                        and gap(i) <= gap(first) * 0.7
                    ):
                        yield i, side, "final_warning", details
                peaks = [k for k in hs if k > b]
                clean = len(peaks) >= 2 and not any(
                    x[k] < level and m[k] > m[p] for k in peaks[-2:]
                )
                ready = (
                    structure
                    and clean
                    and all(side * (averages[i, :3] - averages[i - 1, :3]) > 0)
                    and sma200_ok(side, slope[i, 3])
                )
                for event in state.step(x[i] - level, ready):
                    yield i, side, event, dict(details, Attempt=state.attempt)
                if (i, side) in hooks:
                    yield i, side, (
                        "hook_after" if state.attempt else "hook_before"
                    ), details


def signals(f, asset, group, pivot=5, *, tf="1D"):
    if tf not in ("1D", "1W", "1M"):
        raise ValueError(tf)
    rsi = wilder(f.Close)
    for i, side, event, details in sorted(replay(f, group, tf), key=lambda r: r[0]):
        yield dict(
            asset=asset,
            group=group,
            direction=side,
            confirmed_at=f.index[i],
            timeframe=tf,
            strategy="Roblox 2.6 " + event + ("" if tf == "1D" else " " + tf),
            key=KEYS[event],
            details=details,
            rsi=context(rsi, f.index, i, side, details),
        )


def frames(daily, end, extra=("1W", "1M")):
    """Exclusive UTC cutoff, identical in live scan and replay."""
    daily = daily.loc[daily.index < pd.Timestamp(end)]
    if daily.empty:
        return
    yield "1D", daily
    for tf in extra:
        bars = hook25.completed_periods(daily, end, tf)
        if not bars.empty:
            yield tf, bars


def entries(f, asset, group, pivot=5, *, end=None):
    """Only price breaks are orders. All observations remain in signals()."""
    if f.empty:
        return
    cutoff = (
        pd.Timestamp(end) if end is not None else f.index[-1] + pd.Timedelta(days=1)
    )
    for tf, bars in frames(f, cutoff):
        for row in signals(bars, asset, group, pivot, tf=tf):
            if row["key"] not in (KEYS["breakout"], KEYS["re_breakout"]):
                continue
            # The ledger enters on the NEXT session. Keep the calendar close for auditing.
            close = row["confirmed_at"]
            session = f.index[f.index.searchsorted(close, side="right") - 1]
            yield dict(row, **row["rsi"], period_end=close, confirmed_at=session)
