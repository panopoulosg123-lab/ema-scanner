"""Multi-timeframe 2.5. Inputs are sorted, completed bars. No MA or pivot gate."""
import numpy as np
import pandas as pd
from macd_mtf import macd

APPROACH, HOOK, BREAK = "macd25_approach", "macd25_hook", "macd25_breakout"
LABELS = {APPROACH: "2.5 MACD Approach", HOOK: "2.5 MACD Hook", BREAK: "2.5 Hook Breakout"}


def completed_periods(daily, end, tf):
    """Label by calendar period end. The UTC date end itself is excluded."""
    cutoff = pd.Timestamp(end).normalize()
    rule = {"1W": "W-SUN", "1M": pd.offsets.MonthEnd()}[tf]
    bars = daily.loc[daily.index < cutoff].resample(rule).agg(
        dict(Open="first", High="max", Low="min", Close="last")
    ).dropna()
    return bars.loc[bars.index < cutoff]


def signals(frame):
    if not frame.index.is_monotonic_increasing or not frame.index.is_unique:
        raise ValueError("Expected unique chronological bars")
    g = macd(frame)
    hist, line = g.h.to_numpy(), g.m.to_numpy()
    close = frame.Close.to_numpy()
    for side in (1, -1):
        gap = side*hist
        low = (frame.Low if side == 1 else -frame.High).to_numpy()
        high = (frame.High if side == 1 else -frame.Low).to_numpy()
        pivots = []
        approach = active = None
        for i in range(4, len(frame)):
            j = i-2
            if low[j] < min(low[j-2], low[j-1], low[j+1], low[j+2]):
                pivots = (pivots + [j])[-2:]
            if not gap[i] > 0:
                approach = active = None
                continue
            if active is not None and i-active[0] > 10:
                active = None
            if approach is None and 2*gap[i] <= gap[i-1]:
                divergence = False
                if len(pivots) == 2:
                    a, b = pivots
                    divergence = bool(i-b <= 10 and low[b] < low[a] and side*(line[b]-line[a]) > 0)
                approach = i, divergence
                yield i, side, APPROACH, divergence, None, i
            elif approach is not None and gap[i] > gap[i-1]:
                origin, divergence = approach
                approach = None
                active = i, divergence, max(high[i-10:i])
                yield i, side, HOOK, divergence, float(side*active[2]), origin
            if active is not None and side*close[i] > active[2]:
                hook, divergence, level = active
                yield i, side, BREAK, divergence, float(side*level), hook
                active = None


def events(frame):
    for i, side, key, *_ in signals(frame):
        yield i, side, key


def context(frame):
    c = frame.Close
    values = [c.ewm(span=n, adjust=False).mean().iloc[-1] for n in (8,21)]
    values.extend(c.rolling(n).mean().iloc[-1] for n in (50,200))
    fields = {k:float(v) if np.isfinite(v) else None for k,v in
              zip(('EMA8','EMA21','SMA50','SMA200'), values)}
    fields['MAWidthPct'] = (float(100*(max(values)-min(values))/abs(c.iloc[-1]))
                            if np.isfinite(values).all() and c.iloc[-1] else None)
    return fields


def detail(row):
    if 'Divergence' not in row:
        return ''
    text = ' • με διαφωνία' if row['Divergence'] else ' • χωρίς διαφωνία'
    if row.get('Level') is not None:
        text += f" • επίπεδο {row['Level']:.6g}"
    text += ' • 8/21/50/200 ' + '/'.join(
        f'{row[k]:.6g}' if row.get(k) is not None else '–'
        for k in ('EMA8','EMA21','SMA50','SMA200'))
    if row.get('MAWidthPct') is not None:
        text += f" • εύρος {row['MAWidthPct']:.2f}%"
    return text
