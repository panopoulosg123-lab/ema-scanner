"""Shared evaluation of confirmed signals; not a signal generator."""

import pandas as pd

HORIZONS = (5, 10, 20, 60)
START = "2021-12-24"
END = "2026-12-24"  # exclusive; avoid incomplete current session


def evaluate(bars, signals, cost_bps=0):
    """bars: chronological unique index, Open/Close columns.
    signals: iterable of dicts with confirmed_at, direction (+1/-1),
    asset, group, strategy. All timestamps must match bar index.
    cost_bps: round-trip cost, explicitly supplied by caller.
    """
    if not bars.index.is_unique or not bars.index.is_monotonic_increasing:
        raise ValueError("Bars must be unique and chronological")
    if cost_bps < 0:
        raise ValueError("Negative costs")
    rows = []
    for s in signals:
        t = pd.Timestamp(s["confirmed_at"])
        if not START <= t.strftime("%Y-%m-%d") < END:
            continue
        i = bars.index.get_loc(s["confirmed_at"])
        d = s["direction"]
        if d not in (-1, 1):
            raise ValueError("Invalid direction")
        for h in HORIZONS:
            j = i + h
            if j >= len(bars) or str(bars.index[j])[:10] >= END:
                continue
            entry = float(bars.Open.iloc[i + 1])
            exit_price = float(bars.Close.iloc[j])
            if entry <= 0 or not pd.notna(exit_price):
                continue
            gross = d * (exit_price / entry - 1)
            net = gross - cost_bps / 10000
            rows.append(
                dict(
                    s,
                    horizon=h,
                    year=t.year,
                    gross_return=gross,
                    net_return=net,
                    win=int(net > 0),
                    cost_bps=cost_bps,
                )
            )
    return pd.DataFrame(rows)


def summarize(rows):
    if rows.empty:
        return {}
    out = {}
    for keys in (
        ["horizon"],
        ["strategy", "horizon"],
        ["group", "horizon"],
        ["asset", "horizon"],
        ["strategy", "asset", "horizon"],
        ["strategy", "group", "horizon"],
        ["year", "horizon"],
    ):
        out["/".join(keys)] = (
            rows.groupby(keys, dropna=False)
            .agg(
                signals=("win", "size"),
                win_rate=("win", "mean"),
                mean_net_return=("net_return", "mean"),
            )
            .reset_index()
        )
    return out
