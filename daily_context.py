"""Completed daily bars only. No ranks, trade orders or alert suppression."""
import numpy as np
import pandas as pd
from macd_mtf import macd

PULLBACKS = ("bullish_pullback", "bearish_pullback")


def indicators(f):
    close = f.Close
    m = macd(f)
    d = pd.DataFrame(index=f.index)
    for n in (8, 21):
        d[f"EMA{n}"] = close.ewm(span=n, adjust=False).mean()
    d["SMA200"] = close.rolling(200).mean()
    d["SMA50"] = close.rolling(50).mean()
    d["HistEMA9"] = m.h
    d["HistSMA9"] = m.m - m.m.rolling(9).mean()
    d["Close"] = close
    return d


def pullbacks(f, d):
    """First EMA recross after a recent retracement towards a trending SMA50."""
    events = []
    for sign, key in zip((1, -1), PULLBACKS):
        edge = f.Low if sign == 1 else f.High
        gap = sign * (d.EMA8 - d.EMA21)
        touch = (edge / d.SMA50 - 1).abs() <= .02
        mask = (
            (gap > 0) & (gap.shift() <= 0)
            & (sign * (d.Close - d.EMA8) > 0)
            & (sign * (d.EMA21 - d.SMA50) > 0)
            & (sign * (d.SMA50 - d.SMA200) > 0)
            & (sign * d.SMA50.diff(5) > 0)
            & (sign * d.HistEMA9.diff() > 0)
            & (touch.shift(1).rolling(10).max() == 1)
        )
        for i in np.flatnonzero(mask):
            if i < 199:
                continue
            events.append(dict(strategy=key, stage="CONTINUATION",
                date=f.index[i].isoformat(), direction="LONG" if sign == 1 else "SHORT",
                level=float(d.EMA21.iloc[i]), price=float(d.Close.iloc[i]),
                invalid=float(edge.iloc[i-10:i].min() if sign == 1 else edge.iloc[i-10:i].max())))
    return events


def assessment(f, d, event, i):
    sign = 1 if event["direction"] == "LONG" else -1
    start = f.index.get_loc(pd.Timestamp(event["date"]))
    if i < start:
        raise ValueError("assessment before signal")
    stop = event.get("invalid")
    if stop is None:
        pivot = pd.Timestamp(event["divergence_pivot"])
        stop = float((f.Low if sign == 1 else f.High).at[pivot])
    row = d.iloc[i]
    reasons = []
    if sign * (row.Close - event["level"]) <= 0:
        reasons.append("κλείσιμο εκτός κατεύθυνσης επιπέδου")
    if sign * (row.EMA8 - row.EMA21) < 0:
        reasons.append("αντίθετη σειρά EMA8/21")
    for ma in ("SMA50", "SMA200"):
        if i >= (49 if ma == "SMA50" else 199) and sign * (row.Close - row[ma]) < 0:
            reasons.append("αντίθετη τιμή ως προς " + ma)
    if sign * row.HistEMA9 < 0:
        reasons.append("αντίθετο MACD")
    if row.HistEMA9 * row.HistSMA9 < 0:
        reasons.append("διαφωνία EMA9/SMA9")
    invalid = (sign * (f.Close.iloc[start:i+1] - stop) < 0).any()
    if invalid:
        reasons.insert(0, "υπέρβαση ορίου ακύρωσης σε κλείσιμο")
    status = "INVALIDATED" if invalid else "CONFLICT" if reasons else "ACTIVE"
    vals = {k: float(v) if np.isfinite(v) else None for k, v in row.items()}
    if i < 199:
        vals["SMA200"] = None
    return dict(Status=status, Reason=", ".join(reasons), Level=event["level"],
                Invalidation=stop, AsOf=str(f.index[i].date()), **vals)


def message(ticker, event, ctx):
    def number(key):
        value = ctx[key]
        return "—" if value is None else f"{value:.7g}"
    label = {"structure": "Price Action + MACD divergence",
             PULLBACKS[0]: "Bullish Pullback Continuation",
             PULLBACKS[1]: "Bearish Pullback Continuation"}[event.get("strategy", "structure")]
    icon = {"ACTIVE":"🟢", "CONFLICT":"🟠", "INVALIDATED":"🔴"}[ctx["Status"]]
    return (f"{label} • 1D • {event['direction']} • {ticker}\n"
            f"{event['stage']} | {event['date'][:10]} | Level: {number('Level')} | Close: {number('Close')}\n"
            f"{icon} {ctx['Status']} • {ctx['AsOf']} | Ακύρωση: {number('Invalidation')}\n"
            f"EMA8/21: {number('EMA8')} / {number('EMA21')} • SMA50: {number('SMA50')} • SMA200: {number('SMA200')}\n"
            f"MACD histogram (adjusted) EMA9: {number('HistEMA9')} • SMA9: {number('HistSMA9')}\n"
            + ctx["Reason"]).strip()
