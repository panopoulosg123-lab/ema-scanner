"""Cache adjusted daily Yahoo bars with volume, separately from legacy OHLC."""

import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests

from research.unified_run import END, universe

ROOT = Path("../market-history")
local = threading.local()


def load(t):
    return pd.read_csv(ROOT / f"{t}.csv", index_col=0, parse_dates=True)


def fetch(t):
    path = ROOT / f"{t}.csv"
    if path.exists():
        return
    if not hasattr(local, "session"):
        local.session = requests.Session()
    url = "https://query2.finance.yahoo.com/v8/finance/chart/" + quote(t, safe="")
    resp = local.session.get(
        url,
        params={"range": "10y", "interval": "1d"},
        headers={"User-Agent": "Mozilla/5.0"},
        timeout=25,
    )
    resp.raise_for_status()
    r = resp.json()["chart"]["result"][0]
    idx = (
        pd.to_datetime(r["timestamp"], unit="s", utc=True)
        .tz_convert(r["meta"]["exchangeTimezoneName"])
        .tz_localize(None)
        .normalize()
    )
    f = pd.DataFrame(r["indicators"]["quote"][0], index=idx).rename(columns=str.title)
    cols = ["Open", "High", "Low", "Close"]
    adj = pd.Series(r["indicators"]["adjclose"][0]["adjclose"], index=idx)
    f[cols] = f[cols].mul(adj / f.Close, axis=0)
    f = f.loc[(idx >= "2018-01-01") & (idx < END)].dropna(subset=cols)
    if t == "AAVE-USD":
        f = f.loc["2020-10-04":]
    if f.empty or not f.index.is_unique or not f.index.is_monotonic_increasing:
        raise ValueError("missing or duplicate history")
    f.to_csv(path.with_suffix(".tmp"))
    path.with_suffix(".tmp").replace(path)


def attempt(t):
    try:
        fetch(t)
    except Exception as exc:
        print(t, str(exc)[:100], flush=True)


if __name__ == "__main__":
    ROOT.mkdir(exist_ok=True)
    symbols = ["^ATG", "GREK", "EURUSD=X", "EURJPY=X"] + [
        "EUR" + i["ticker"][3:6] + "=X"
        for i in universe(True)
        if i["market"] == "Forex"
    ]
    symbols += [i["ticker"] for i in universe(False) + universe(True)]
    with ThreadPoolExecutor(5) as pool:
        list(pool.map(attempt, dict.fromkeys(symbols)))
