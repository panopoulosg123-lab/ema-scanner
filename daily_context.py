"""Completed daily bars only. No ranks, trade orders or alert suppression."""
import numpy as np
import pandas as pd
from macd_mtf import macd

CONTINUATIONS = ("bullish_continuation", "bearish_continuation")


NAMES = dict(zip(CONTINUATIONS, ("Bullish Continuation", "Bearish Continuation")))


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


CONFIRM_BARS = 3


def continuations(f, d):
    """Replay the first confirmed continuation of each ordered daily retracement."""
    events = []
    for sign, key in zip((1, -1), CONTINUATIONS):
        edge = (f.Low if sign == 1 else f.High).to_numpy()
        gap = sign * (d.EMA8 - d.EMA21)
        ordered = ((gap > 0) & (sign * (d.EMA21 - d.SMA50) > 0)).to_numpy()
        above = (sign * (d.Close - d.EMA8) > 0).to_numpy()
        # A deeper excursion through the SMA is permitted in either direction.
        near = (sign * (edge / d.SMA50 - 1) <= .02 + 1e-12).to_numpy()
        shrinking = (gap.diff() < 0).to_numpy()
        improving = sign * d.HistEMA9.diff() > 0
        ready = (
            (sign * (d.SMA50 - d.SMA200) > 0)
            & (sign * d.SMA50.diff(5) > 0)
            & (sign * d.EMA8.diff() > 0)
            & (sign * d.EMA21.diff() > 0)
            & (gap.diff() > 0)
            & (improving.rolling(CONFIRM_BARS).sum() == CONFIRM_BARS)
        ).to_numpy()
        start = None
        for i in range(1, len(f)):
            if not ordered[i] or not ordered[i-1]:
                start = None
                continue
            if above[i-1] and not above[i]:
                start = i
            if start is None or i <= start or i-start > 10 or i < 199:
                continue
            if not (above[i] and ready[i] and near[start:i].any() and shrinking[start:i].any()):
                continue
            window = edge[i-10:i]
            events.append(dict(strategy=key, stage="CONTINUATION",
                date=f.index[i].isoformat(), direction="LONG" if sign == 1 else "SHORT",
                level=float(d.EMA21.iloc[i]), price=float(d.Close.iloc[i]),
                correction=f.index[start].date().isoformat(),
                invalid=float(window.min() if sign == 1 else window.max())))
            start = None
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
    continuation = event.get("strategy") in CONTINUATIONS
    if continuation:
        if sign * (row.EMA8 - row.EMA21) == 0 or sign * (row.EMA21 - row.SMA50) <= 0:
            reasons.append("αλλαγή σειράς κινητών")
        if i > 0 and sign * (row.HistEMA9 - d.HistEMA9.iloc[i-1]) <= 0:
            reasons.append("εξασθένηση ιστογράμματος MACD")
    elif sign * row.HistEMA9 < 0:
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
    if continuation:
        vals["CorrectionStart"] = event["correction"]
    return dict(Status=status, Reason=", ".join(reasons), Level=event["level"],
                Invalidation=stop, AsOf=str(f.index[i].date()), **vals)


def message(ticker, event, ctx):
    def number(key):
        value = ctx[key]
        return "—" if value is None else f"{value:.7g}"
    label = {"structure": "Price Action + MACD divergence",
             **NAMES}[event.get("strategy", "structure")]
    icon = {"ACTIVE":"🟢", "CONFLICT":"🟠", "INVALIDATED":"🔴"}[ctx["Status"]]
    detail = (f"Διόρθωση από {event['correction']} • σειρά 8/21/50 χωρίς διασταύρωση\n"
              if "correction" in event else "")
    return (f"{label} • 1D • {event['direction']} • {ticker}\n"
            f"{detail}{event['stage']} | {event['date'][:10]} | Level: {number('Level')} | Close: {number('Close')}\n"
            f"{icon} {ctx['Status']} • {ctx['AsOf']} | Ακύρωση: {number('Invalidation')}\n"
            f"EMA8/21: {number('EMA8')} / {number('EMA21')} • SMA50: {number('SMA50')} • SMA200: {number('SMA200')}\n"
            f"MACD histogram (adjusted) EMA9: {number('HistEMA9')} • SMA9: {number('HistSMA9')}\n"
            + ctx["Reason"]).strip()
