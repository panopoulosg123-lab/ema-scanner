"""Five-year causal event study using the production indicator rules."""
import argparse
import time
import traceback
from wave3_daily import events as daily_wave3
from wave_degree import events as degree_events
from hook25 import events as hook25_events, completed_periods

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

def indicators(close):
    return scanner.indicators(close)


def events(frame, ticker, timeframe, weekly, hook_only=False, include_hook=True):
    close = frame.Close
    rows = []
    waves = {}
    sources = []
    if timeframe == "1D" and not hook_only:
        sources.extend([daily_wave3(frame), degree_events(frame)])
    if include_hook:
        sources.append(hook25_events(frame))
    for source in sources:
        for pos, side, stage in source:
            waves.setdefault(pos, []).append(("LONG " if side == 1 else "SHORT ") + stage)
    for i in range(1, len(frame)-1):
        date = frame.index[i]
        if i % 250 == 0:
            print(f"  {ticker} {timeframe}: {i}/{len(frame)-1} bars", flush=True)
        if not START <= date < END:
            continue
        # Match production's rolling three-year input window.
        history = close.iloc[:i+1]
        history = history[history.index > date-pd.DateOffset(years=3)]
        result = indicators(history) if not hook_only and i >= 50 and timeframe in ("1D", "1W") else None
        alert = result.get("Alert") if result else None
        alerts = waves.get(i, [])
        if isinstance(alert, str) and alert.startswith(("LONG ", "SHORT ")):
            alerts.append(alert)
        for alert in alerts:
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
            weekly = events(w,ticker,"1W",w,include_hook=False)
            monthly = events(completed_periods(f, END, "1M"),ticker,"1M",w,hook_only=True)
            weekly.extend(events(completed_periods(f, END, "1W"),ticker,"1W",w,hook_only=True))
            rows.extend(daily + weekly + monthly)
            coverage.append(dict(ticker=ticker,status="ok",daily_bars=len(f),weekly_bars=len(w),
                                 first_date=f.index[0],last_date=f.index[-1],
                                 daily_event_horizons=len(daily),weekly_event_horizons=len(weekly),monthly_event_horizons=len(monthly)))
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



def system_replay(frame, timeframe, independent_votes=None):
    """Versioned event study. Supply dated (family, direction, stage) triples
    from other methods when available. No inference from future returns.
    """
    import confluence as cf
    from system_scan import replay, vote, stamp
    if timeframe not in cf.FRAMES:
        raise ValueError(timeframe)
    grouped = {}
    for i, _, events_at_bar in replay(frame, timeframe):
        grouped.setdefault(i, []).extend(events_at_bar)
    book = {}
    view = cf.assess({})
    dates = [stamp(timeframe, x) for x in frame.index]
    for i, date in enumerate(dates):
        votes = list((independent_votes or {}).get(date, []))
        rows = list(grouped.get(i, []))
        for row in rows:
            v = vote(row["Strategy"], row["Direction"], row["Stage"])
            if v:
                votes.append(v)
        bars = dates[max(0, i-9):i+1]
        book = cf.advance(book, bars, votes)
        current = cf.assess({timeframe:dict(bars=bars, votes=book)})
        changes = cf.changes(view, current)
        if changes:
            rows.append(dict(Strategy="confluence", Stage=", ".join(changes),
                             Text=cf.describe(current) or cf.describe(view), Direction="NEUTRAL"))
        view = current
        for row in rows:
            record = dict(row, Version="system-v1", Timeframe=timeframe, Date=date)
            if row["Direction"] in cf.SIDES and i+1 < len(frame):
                entry = frame.Open.iloc[i+1]
                sign = 1 if row["Direction"]=="LONG" else -1
                for horizon in HORIZONS:
                    if i+horizon < len(frame) and entry>0:
                        record[f"net_{horizon}"] = sign*(frame.Close.iloc[i+horizon]/entry-1)-COST
            yield record


def confluence_replay(timeline):
    """Stream (known_at_utc, ticker, timeframe, close_label, votes).
    Group simultaneous observations before evaluating MTF. The caller supplies
    empty bars too, so expiry follows trading sessions and not calendar time.
    """
    from itertools import groupby
    import confluence as cf
    books = {}
    last = None
    for timestamp, updates in groupby(timeline, key=lambda x: x[0]):
        if last is not None and timestamp < last:
            raise ValueError("Non-chronological observations")
        last = timestamp
        batch = {}
        for _,ticker,tf,label,votes in updates:
            if tf not in cf.FRAMES:
                raise ValueError(tf)
            batch.setdefault(ticker,{}).setdefault((tf,label),[]).extend(votes)
        for ticker, changes in batch.items():
            current = books.setdefault(ticker,{})
            before = cf.assess(current,True)
            for (tf,label), events_here in changes.items():
                previous = current.get(tf,dict(bars=[],votes={}))
                if previous["bars"] and label < previous["bars"][-1]:
                    raise ValueError("Regressing candle")
                bars = list(dict.fromkeys(previous["bars"]+[label]))[-10:]
                current[tf] = dict(bars=bars,votes=cf.advance(previous["votes"],bars,events_here))
                a,b = cf.assess({tf:previous}),cf.assess({tf:current[tf]})
                diff = cf.changes(a,b)
                if diff:
                    yield dict(Version="system-v1",Ticker=ticker,AsOf=timestamp,Timeframe=tf,
                               Stage=diff,Text=cf.describe(b) or cf.describe(a))
            after = cf.assess(current,True)
            diff = cf.changes(before,after,True)
            if diff:
                yield dict(Version="system-v1",Ticker=ticker,AsOf=timestamp,Timeframe="MTF",
                           Stage=diff,Text=cf.describe(after,True) or cf.describe(before,True))
