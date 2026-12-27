"""ROBLOX 2.7 reads the exact confirmed close pivots used by 2.6."""

import numpy as np


def wilder(close, period=14):
    changes = close.diff()
    gains = changes.clip(lower=0)
    losses = -changes.clip(upper=0)

    def smooth(values):
        seed = values.iloc[1 : period + 1].mean()
        values = values.copy()
        values.iloc[:period] = np.nan
        if len(values) > period:
            values.iloc[period] = seed
        return values.ewm(alpha=1 / period, adjust=False).mean()

    up, down = smooth(gains), smooth(losses)
    return (100 * up / (up + down)).mask(up + down == 0, 50).to_numpy()


def context(values, index, i, side, details):
    def value(j):
        return round(float(values[j]), 3) if np.isfinite(values[j]) else None

    info = {"RSI14": value(i)}
    if "Anchor" not in details:
        return info
    for name in ("Anchor", "Pivot", "Previous", "Reference"):
        j = index.get_loc(details[name])
        info["RSI" + name] = value(j)
    for name, first, last in (
        ("Regular", "Anchor", "Pivot"),
        ("Hidden", "Previous", "Reference"),
    ):
        a, b = (values[index.get_loc(details[k])] for k in (first, last))
        # LONG: lower price low and lower price high both need rising RSI.
        info["RSI" + name] = bool(side * (b - a) > 0) if np.isfinite(a + b) else None
    return info


def detail(row):
    def number(key):
        value = row.get("RSI" + key)
        return "—" if value is None else f"{value:.2f}"

    text = " • RSI(14) " + number("14")
    for key, label, a, b in (
        ("Regular", "κανονική", "Anchor", "Pivot"),
        ("Hidden", "κρυφή", "Previous", "Reference"),
    ):
        if "RSI" + key in row:
            result = {True: "ναι", False: "όχι", None: "—"}[row["RSI" + key]]
            text += f" • {label} {result} ({number(a)}→{number(b)})"
    return text
