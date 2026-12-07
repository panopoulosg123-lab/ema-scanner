"""Five-year causal event study using the production indicator rules."""
import argparse
import time
import traceback
from unittest.mock import patch

import numpy as np
import pandas as pd
import yfinance as yf
from pathlib import Path
import scanner
from scanner import UNIVERSES

START = pd.Timestamp("2021-12-07")
END = pd.Timestamp("2026-12-07")
HORIZONS = (5, 10, 20, 60)
COST = 0.002  # assumed round-trip cost, not measured
TICKERS = ["SPY", "QQQ"] + [t for t in UNIVERSES["US Stocks"].values() if t not in ("SPY", "QQQ")]
OUT = Path("backtest_results")

# The production indicators only consume the last breakout value. Replay from
# the latest eligible crossover, since every crossover resets the state.
# Retain the exact rolling history window and pandas moving averages.
def last_breakout(close, expansion=0.02, convergence=0.01, max_bars=52):
    price = close.to_numpy(dtype=float)
    a = close.ewm(span=8, adjust=False).mean().to_numpy()
    b = close.ewm(span=21, adjust=False).mean().to_numpy()
    c = close.rolling(50).mean().to_numpy()
    d = a - b
    last = len(price) - 1
    result = pd.Series([None], dtype=object)
    if last < 50:
        return result
    first = max(50, last - max_bars)
    crosses = np.flatnonzero(
        ((d[first-1:last] <= 0) & (d[first:last+1] > 0)) |
        ((d[first-1:last] >= 0) & (d[first:last+1] < 0))
    )
    if not len(crosses):
        return result
    start = first + int(crosses[-1])
    direction = 1 if d[start] > 0 else -1
    phase = 1
    origin = (np.min if direction > 0 else np.max)(price[max(0,start-21):start+1])
    for i in range(start, last+1):
        if not all(pd.notna(v) for v in (price[i], d[i], d[i-1], c[i])) or price[i] <= 0:
            break
        if direction*d[i] <= 0 or i-start > max_bars or direction*(price[i]-origin) < 0:
            break
        ordered = direction*(b[i]-c[i]) > 0
        spread = abs(a[i]-c[i])/price[i]
        if phase == 1:
            if ordered and spread >= expansion:
                phase = 2
            continue
        if not ordered:
            break
        if phase == 2:
            old_spread = abs(a[i-1]-c[i-1])/price[i-1]
            if spread <= convergence and spread < old_spread and abs(d[i]) < abs(d[i-1]):
                phase = 3
            continue
        if spread > convergence:
            phase = 2
            continue
        slopes_ok = (direction*(a[i]-a[i-1]) > 0
                     and direction*(b[i]-b[i-1]) > 0
                     and direction*(c[i]-c[i-1]) >= 0)
        if (slopes_ok and direction*(price[i]-a[i]) > 0
                and direction*(price[i-1]-a[i-1]) <= 0
                and direction*(price[i]-price[i-1]) > 0):
            if i == last:
                result.iloc[0] = ("LONG" if direction > 0 else "SHORT") + " WAVE 3 BREAKOUT"
            break
    return result


def indicators(close):
    # Local to this backtest call; scanner.py remains untouched.
    # A real None prevents pandas NaN from masking WARNING/CONFIRMED/EXPANSION.
    with patch.object(scanner, "breakout_signals", last_breakout):
        return scanner.indicators(close)


def events(frame, ticker, timeframe, weekly):
    close = frame.Close
    rows = []
    for i in range(50, len(frame)-1):
        date = frame.index[i]
        if i % 250 == 0:
            print(f"  {ticker} {timeframe}: {i}/{len(frame)-1} bars", flush=True)
        if not START <= date < END:
            continue
        # Match production's rolling three-year input window.
        history = close.iloc[:i+1]
        history = history[history.index > date-pd.DateOffset(years=3)]
        result = indicators(history)
        if not result:
            continue
        alert = result.get("Alert")
        if not isinstance(alert, str) or not alert.startswith(("LONG ", "SHORT ")):
            continue
        sign = 1 if alert.startswith("LONG ") else -1
        w = weekly.loc[weekly.index <= date, "Close"]
        w = w[w.index > date-pd.DateOffset(years=3)]
        context = indicators(w) if timeframe == "1D" else None
        aligned = context["Direction"] == ("LONG" if sign==1 else "SHORT") if context else None
        entry = float(frame.Open.iloc[i+1])
        if entry <= 0:
            continue
        for h in HORIZONS:
            if i+h >= len(frame):
                continue
            path = frame.iloc[i+1:i+h+1]
            ret = sign*(float(path.Close.iloc[-1])/entry-1)
            high = float(path.High.max())/entry-1
            low = float(path.Low.min())/entry-1
            rows.append(dict(ticker=ticker,timeframe=timeframe,date=date,alert=alert,
                weekly_aligned=aligned,horizon=h,entry_date=path.index[0],exit_date=path.index[-1],
                gross_return=ret,net_return=ret-COST,mfe=max(0,high if sign==1 else -low),
                mae=min(0,low if sign==1 else -high)))
    return rows

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("smoke", "full"), default="smoke")
    args = parser.parse_args()
    tickers = TICKERS if args.mode == "full" else ["SPY", "QQQ"]
    OUT.mkdir(exist_ok=True)
    rows, errors, coverage = [], [], []
    started = time.monotonic()
    print(f"Backtest {args.mode}: {len(tickers)} symbols", flush=True)
    for number, ticker in enumerate(tickers, 1):
        print(f"[{number}/{len(tickers)}] {ticker}: downloading", flush=True)
        t0 = time.monotonic()
        try:
            f = yf.download(ticker,start="2018-12-01",end=str(END.date()),auto_adjust=True,progress=False,threads=False,timeout=30)
            if isinstance(f.columns,pd.MultiIndex):
                f.columns = f.columns.get_level_values(0)
            f = f[["Open","High","Low","Close"]].dropna().sort_index()
            f = f.loc[np.isfinite(f).all(axis=1) & (f > 0).all(axis=1)]
            if len(f) < 51 or not ((f.index >= START) & (f.index < END)).any():
                raise ValueError("insufficient history in requested period")
            if f.index.tz is not None:
                f.index = f.index.tz_localize(None)
            w = f.resample("W-FRI").agg({"Open":"first","High":"max","Low":"min","Close":"last"}).dropna()
            w = w[w.index < END]
            print(f"  {ticker}: {len(f)} daily bars; evaluating", flush=True)
            daily = events(f,ticker,"1D",w)
            weekly = events(w,ticker,"1W",w)
            rows.extend(daily + weekly)
            coverage.append(dict(ticker=ticker,status="ok",daily_bars=len(f),weekly_bars=len(w),
                                 first_date=f.index[0],last_date=f.index[-1],
                                 daily_event_horizons=len(daily),weekly_event_horizons=len(weekly)))
            print(f"[{number}/{len(tickers)}] {ticker}: {len(daily)+len(weekly)} event-horizon rows, {time.monotonic()-t0:.1f}s", flush=True)
        except Exception as exc:
            errors.append({"ticker":ticker,"error":str(exc),"traceback":traceback.format_exc()})
            coverage.append(dict(ticker=ticker,status="error"))
            print(f"  {ticker}: {exc}", flush=True)
        # Checkpoint after every symbol, not only after the full run.
        pd.DataFrame(errors,columns=["ticker","error","traceback"]).to_csv(OUT/"errors.csv",index=False)
        pd.DataFrame(coverage).to_csv(OUT/"coverage.csv",index=False)
        columns = ["ticker","timeframe","date","alert","weekly_aligned","horizon","entry_date","exit_date",
                   "gross_return","net_return","mfe","mae"]
        pd.DataFrame(rows,columns=columns).to_csv(OUT/"events.csv",index=False)
    print(f"Completed {len(tickers)-len(errors)}/{len(tickers)} symbols in {time.monotonic()-started:.1f}s", flush=True)
    if not rows:
        print("No measurable signals; consult coverage.csv and errors.csv", flush=True)
    df = pd.DataFrame(rows,columns=columns)
    df.to_csv(OUT/"events.csv",index=False)
    df["win"] = df.net_return > 0
    df["weekly_aligned"] = df.weekly_aligned.fillna("N/A")
    summary = df.groupby(["timeframe","alert","weekly_aligned","horizon"]).agg(
        count=("win","size"),win_rate=("win","mean"),mean_net=("net_return","mean"),
        median_net=("net_return","median"),mean_mfe=("mfe","mean"),mean_mae=("mae","mean"))
    summary.to_csv(OUT/"summary.csv")
    print(summary.to_string(), flush=True)
    if errors:
        raise SystemExit("Incomplete run: check coverage.csv and errors.csv")

if __name__ == "__main__":
    main()

