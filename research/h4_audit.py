"""Audit native H4 paper fills without combining asynchronous exchange clocks."""

from pathlib import Path

import pandas as pd
import yfinance as yf

import official_h4 as h
from research.unified_run import END, universe


def run():
    root = Path("../intra")
    now = pd.Timestamp(END, tz="UTC")
    yf.set_tz_cache_location("../prices/yf")
    refs = {}
    for t, m in [("^ATG", "Greek Stocks"), ("GREK", "US ETFs")]:
        try:
            path = root / f"{t}.4"
            if not path.exists():
                h.download(t, m, now).to_csv(path)
            a = pd.read_csv(path, index_col=0, parse_dates=True)
            if len(a) >= 250:
                refs["greek"] = a.Close
                print("Reference", t, flush=True)
                break
        except Exception as exc:
            print(str(exc)[:120])
    rows = []
    cov = []
    for item in universe(False):
        t, m = item["ticker"], item["market"]
        f = pd.read_csv(root / f"{t}.4", index_col=0, parse_dates=True)
        status = "short" if len(f) < 201 else "ok"
        if m == "Greek Stocks" and not refs:
            status = "benchmark unavailable"
        if status == "ok":
            trades, _ = h.compute(f, t, m, refs)
            rows.extend(trades)
        cov.append(
            {
                "asset": t,
                "first": f.index[0],
                "last": f.index[-1],
                "bars": len(f),
                "status": status,
                "mtf": (root / f"{t}.mt4").exists(),
            }
        )
    pd.DataFrame(rows).to_csv(root / "native-paper.csv", index=False)
    pd.DataFrame(cov).to_csv(root / "coverage.csv", index=False)


if __name__ == "__main__":
    run()
