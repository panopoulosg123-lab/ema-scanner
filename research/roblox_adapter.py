"""Experimental daily LONG reversal; MACD required, RSI optional."""

import pandas as pd
from research.unified_backtest_metrics import evaluate


def signals(frame, asset, group, pivot=5):
    c = frame.Close
    m = c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    d = c.diff()
    g = d.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    l = (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    r = 100 - 100 / (1 + g / l)
    low = frame.Low.to_numpy()
    high = frame.High.to_numpy()
    mom = m.to_numpy()
    lows = []
    anchor = None
    hidden = None
    candidate = None
    for i in range(2 * pivot, len(frame)):
        j = i - pivot
        if low[j] < min(low[j - pivot : j]) and low[j] < min(low[j + 1 : i + 1]):
            if anchor is None and lows:
                a = lows[-1]
                if low[j] > low[a] and mom[j] < mom[a]:
                    anchor = a
                    hidden = j
            elif anchor is not None:
                if (
                    low[j] < low[hidden]
                    and low[j] < low[anchor]
                    and mom[j] > mom[anchor]
                ):
                    candidate = (j, max(high[anchor + 1 : j]), False)
                elif candidate is not None and low[j] > low[candidate[0]]:
                    candidate = (candidate[0], candidate[1], True)
            lows.append(j)
        if candidate is not None:
            b, level, hl = candidate
            if low[i] < low[b]:
                candidate = None
            elif hl and c.iloc[i] > level:
                yield dict(
                    confirmed_at=frame.index[i],
                    direction=1,
                    asset=asset,
                    group=group,
                    strategy="Roblox MACD",
                    timeframe="1D",
                )
                # Compare RSI around the same price pivots, never future to confirmation.
                ra = r.iloc[max(0, anchor - 2) : anchor + 3].min()
                rb = r.iloc[max(0, b - 2) : min(i + 1, b + 3)].min()
                if pd.notna(ra) and pd.notna(rb) and rb > ra:
                    yield dict(
                        confirmed_at=frame.index[i],
                        direction=1,
                        asset=asset,
                        group=group,
                        strategy="Roblox MACD + RSI",
                        timeframe="1D",
                    )
                anchor = hidden = candidate = None


def run(frame, asset, group, cost_bps):
    return evaluate(frame, signals(frame, asset, group), cost_bps=cost_bps)
