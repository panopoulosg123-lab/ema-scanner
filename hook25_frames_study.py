"""Multi-frame 2.5 replay. Input folders 1d and hours contain adjusted OHLC[V]."""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from hook25 import completed_periods, signals
from hook25_study import HORIZONS
from official_h4 import aggregate, EQUITY, schedule

END = pd.Timestamp("2026-12-25")
START = END - pd.DateOffset(years=5)


def run(root, out):
    out.mkdir(exist_ok=True, parents=True)
    assets = json.loads(Path(__file__).with_name("official_universe.json").read_text())
    cutoff = END.tz_localize("UTC") + pd.Timedelta(minutes=5)
    sessions = {k: schedule(k, cutoff) for k in EQUITY}
    rows, coverage = [], []
    for item in assets:
        symbol, market = item["ticker"], item["market"]
        frames = {}
        daily = root / "1d" / (symbol + ".csv")
        hourly = root / "hours" / (symbol + ".csv")
        if daily.exists():
            f = pd.read_csv(daily, index_col=0, parse_dates=True)
            frames["1D"] = f.loc[f.index < END]
            for tf in ("1W", "1M"):
                frames[tf] = completed_periods(f, END, tf)
        if hourly.exists():
            raw = pd.read_csv(hourly, index_col=0, parse_dates=True)
            frames["H4"] = aggregate(raw, market, cutoff, sessions.get(market))
        for tf in ("1D", "1W", "1M", "H4"):
            f = frames.get(tf)
            if f is None or f.empty:
                coverage.append((symbol, tf, 0, None, None))
                continue
            coverage.append((symbol, tf, len(f), f.index[0], f.index[-1]))
            opening, closing = f.Open.to_numpy(), f.Close.to_numpy()
            for i, side, key, divergence, _, _ in signals(f):
                if f.index[i] < START:
                    continue
                returns = [
                    side * (closing[i+h] / opening[i+1] - 1) - .002
                    if i+h < len(f) and opening[i+1] > 0 else np.nan
                    for h in HORIZONS
                ]
                rows.append((symbol, tf, f.index[i], key, side, divergence, *returns))
    df = pd.DataFrame(rows, columns=["Ticker","Frame","Date","Strategy","Side","Divergence",*HORIZONS])
    groups = df.groupby(["Frame","Strategy","Side"])
    summary = groups.size().to_frame("signals")
    for h in HORIZONS:
        summary[f"count_{h}"] = groups[h].count()
        summary[f"median_{h}"] = groups[h].median()
    summary.to_csv(out/"summary.csv")
    df.loc[df.Ticker == "INTC"].to_csv(out/"intel.csv", index=False)
    pd.DataFrame(coverage, columns=["Ticker","Frame","Bars","First","Last"]).to_csv(
        out/"coverage.csv", index=False)
    print(summary)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
