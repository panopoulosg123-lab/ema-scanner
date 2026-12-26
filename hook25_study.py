"""Reproduce the daily 2.5 event study from adjusted OHLC files named SYMBOL.csv."""
import json
from pathlib import Path
import sys

import numpy as np
import pandas as pd

from hook25 import signals

HORIZONS = (5, 10, 20, 60)


def study(cache, output):
    universe = json.loads(Path(__file__).with_name("official_universe.json").read_text())
    rows = []
    missing = []
    for item in universe:
        ticker = item["ticker"]
        path = cache / (ticker + ".csv")
        if not path.exists():
            missing.append(ticker)
            continue
        frame = pd.read_csv(path, index_col=0).loc["2019-01-01":"2026-12-24"]
        opening, closing = frame.Open.to_numpy(), frame.Close.to_numpy()
        for i, side, key, divergence, _, _ in signals(frame):
            if frame.index[i] < "2021-12-25":
                continue
            returns = [
                side * (closing[i+h] / opening[i+1] - 1) - .002
                if i+h < len(frame) and opening[i+1] > 0 else np.nan
                for h in HORIZONS
            ]
            rows.append((ticker, frame.index[i], key, side, divergence, *returns))
    df = pd.DataFrame(rows, columns=["Ticker", "Date", "Strategy", "Side", "Divergence", *HORIZONS])
    groups = df.groupby(["Strategy", "Side", "Divergence"])
    summary = groups.size().to_frame("signals")
    for h in HORIZONS:
        summary[f"count_{h}"] = groups[h].count()
        summary[f"median_{h}"] = groups[h].median()
    summary.to_csv(output)
    print("Missing files", missing)
    print(summary)


if __name__ == "__main__":
    study(Path(sys.argv[1]), Path(sys.argv[2]))
