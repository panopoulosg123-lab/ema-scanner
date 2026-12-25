import yfinance as yf

import official_h4 as h
from pathlib import Path
import pandas as pd
from research.unified_run import END, universe
from run_macd_mtf import frames

if __name__ == "__main__":
    yf.set_tz_cache_location("../prices/yf")
    p = Path("../intra")
    p.mkdir(exist_ok=True)
    now = pd.Timestamp(END, tz="UTC")
    for item in universe(False):
        t, m = item["ticker"], item["market"]
        try:
            f, raw = h.download(t, m, now, include_raw=True)
            two = h.aggregate(raw, m, now, hours=2)
            f.to_csv(p / (t + ".4"))
            two.to_csv(p / (t + ".2"))
            print(t, len(f), flush=True)
        except Exception as e:
            print(t, str(e)[:120], flush=True)
        if not (p / f"{t}.mt4").exists():
            try:
                for j, x in enumerate(frames(t, now)):
                    x.to_csv(p / f"{t}.mt{j}")
            except Exception as e:
                print(t, str(e)[:120], flush=True)
