"""Reproduce the two official daily routes including the paper trade cooldown."""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

import official_scanner as live
from research.market_history import ROOT, load
from research.unified_run import END, START, universe

OUT = Path("../champion-cache")
COLS = ["Open", "High", "Low", "Close"]


def bars(t):
    f = load(t)
    valid = (
        np.isfinite(f[COLS]).all(axis=1) & (f[COLS] > 0).all(axis=1) & (f.High >= f.Low)
    )
    return f.loc[valid]


def replay(f, t, m, refs):
    rows = []
    for policy in live.policies(m):
        rule = policy["rule"]
        g = live.base.candidate_signals(f, t, m, rule, refs).reset_index(drop=True)
        if g.empty:
            continue
        features = pd.DataFrame(live.addon.indicators(f, g))
        if len(features) != len(g):
            raise ValueError("geometry")
        g = g.join(features.set_index("idx"))
        for row in live.paper.simulate(f, g[g[policy["gate"]]], rule):
            if row["signal_date"] >= pd.Timestamp(START):
                rows.append(dict(row, gate=policy["gate"], plan=rule["exit"]))
    return rows


def process(item):
    t, m = item["ticker"], item["market"]
    dest = OUT / f"{t}.json"
    if dest.exists() or not (ROOT / f"{t}.csv").exists():
        return
    try:
        f = bars(t)
        if (
            len(f) < 201
            or f.index[-1] < pd.Timestamp(END) - pd.Timedelta(days=7)
            or f.loc[START:].empty
        ):
            raise ValueError("short/stale")
        if f.loc[START:].index.to_series().diff().max() > pd.Timedelta(days=14):
            raise ValueError("gap")
        refs = {}
        if m == "Greek Stocks":
            for key in ("^ATG", "GREK"):
                if (ROOT / f"{key}.csv").exists():
                    ref = bars(key)
                    if (
                        len(ref) >= 250
                        and (pd.Timestamp(END) - ref.index[-1]).days <= 5
                    ):
                        refs["greek"] = ref.Close
                        break
            if not refs:
                raise ValueError("missing benchmark")
        rows = replay(f, t, m, refs)
        dest.with_suffix(".tmp").write_text(json.dumps(rows, default=str))
        dest.with_suffix(".tmp").replace(dest)
    except Exception as exc:
        print(t, type(exc).__name__, str(exc)[:120], flush=True)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    with ProcessPoolExecutor(3) as pool:
        list(pool.map(process, universe(True)))
