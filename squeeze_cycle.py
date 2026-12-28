"""Replay a compression from its first closed bar. No future OHLC."""

import pandas as pd


def inside(f):
    c = f.Close
    tr = pd.concat(
        [f.High - f.Low, (f.High - c.shift()).abs(), (f.Low - c.shift()).abs()], axis=1
    ).max(axis=1)
    seed = tr.iloc[19:].copy()
    if seed.empty:
        return pd.Series(False, index=f.index)
    seed.iloc[0] = tr.iloc[:20].mean()
    atr = seed.ewm(alpha=1 / 20, adjust=False).mean().reindex(c.index)
    mid = c.rolling(20).mean()
    width = 2 * c.rolling(20).std(ddof=0)
    center = c.ewm(span=20, adjust=False).mean()
    return (mid - width > center - atr) & (mid + width < center + atr)


def replay(closes, mask):
    length = 0
    pending = None
    for i, (price, on) in enumerate(zip(closes, mask)):
        events = []
        if on:
            if not length:
                low = high = price
            length += 1
            low = min(price, low)
            high = max(price, high)
            if length in (5, 10, 20):
                events.append((str(length), "NEUTRAL", low, high, length))
            if length >= 5:
                if pending and pending["confirmed"]:
                    events.append(
                        (
                            "Reset",
                            pending["side"],
                            pending["lo"],
                            pending["hi"],
                            pending["n"],
                        )
                    )
                pending = None
        else:
            if length >= 5:
                pending = dict(lo=low, hi=high, n=length, side=None, confirmed=False)
                events.append(("Release", "NEUTRAL", low, high, length))
            length = 0
        if pending:
            lo, hi, n = pending["lo"], pending["hi"], pending["n"]
            side = "LONG" if price > hi else "SHORT" if price < lo else None
            if pending["confirmed"]:
                if side != pending["side"]:
                    events.append(("False Breakout", pending["side"], lo, hi, n))
                    pending = None
            elif side and pending["side"] == side:
                pending["confirmed"] = True
                events.append(("Confirmed", side, lo, hi, n))
            else:
                pending["side"] = side
        yield length, events, pending.copy() if pending else None


def context(f):
    c = f.Close
    averages = [c.ewm(span=n, adjust=False).mean() for n in (8, 21)]
    averages.extend(c.rolling(n).mean() for n in (50, 200))
    macd = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    hist = macd - macd.ewm(span=9, adjust=False).mean()
    return averages, macd, hist


def detail(f, ctx, i, start):
    av, m, h = ctx
    values = {
        k: x.iloc[i]
        for k, x in zip(("EMA8", "EMA21", "SMA50", "SMA200"), av)
        if pd.notna(x.iloc[i])
    }
    values["Close"] = f.Close.iloc[i]
    slopes = {
        k: float(x.iloc[i] - x.iloc[i - 1])
        for k, x in zip(("EMA8", "EMA21", "SMA50", "SMA200"), av)
        if pd.notna(x.iloc[i - 1])
    }

    def cross(a):
        return (
            "↑"
            if a.iloc[i - 1] <= 0 < a.iloc[i]
            else "↓" if a.iloc[i - 1] >= 0 > a.iloc[i] else "—"
        )

    def gap(j):
        a = [x.iloc[j] for x in av if pd.notna(x.iloc[j])]
        return max(a) - min(a)

    return dict(
        Order=" ≥ ".join(sorted(values, key=values.get, reverse=True)),
        Slopes=str(slopes),
        Converging=bool(gap(i) < gap(i - 1)),
        MACD=float(m.iloc[i]),
        Histogram=float(h.iloc[i]),
        HistChange=float(h.iloc[i] - h.iloc[i - 1]),
        Cross=cross(h),
        Zero=cross(m),
        PriceAction=float(f.Close.iloc[i] - f.Close.iloc[i - 1]),
        CompressionStart=str(f.index[start]),
        PriorTrend=(
            " > ".join(
                sorted(
                    (
                        k
                        for k, x in zip(("EMA8", "EMA21", "SMA50", "SMA200"), av)
                        if pd.notna(x.iloc[start - 1])
                    ),
                    key=lambda k: av[
                        ("EMA8", "EMA21", "SMA50", "SMA200").index(k)
                    ].iloc[start - 1],
                    reverse=True,
                )
            )
            if start
            else None
        ),
        PriorMove=(
            float(f.Close.iloc[start - 1] - f.Close.iloc[start - 2])
            if start >= 2
            else None
        ),
    )
