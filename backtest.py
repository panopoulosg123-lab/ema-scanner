"""Five-year causal event study using the production indicator rules."""
import pandas as pd
import yfinance as yf
from pathlib import Path
from scanner import indicators, UNIVERSES

START = pd.Timestamp("2021-12-07")
END = pd.Timestamp("2026-12-07")
HORIZONS = (5, 10, 20, 60)
COST = 0.002  # assumed round-trip cost, not measured
TICKERS = ["SPY", "QQQ"] + [t for t in UNIVERSES["US Stocks"].values() if t not in ("SPY", "QQQ")]
OUT = Path("backtest_results")

def events(frame, ticker, timeframe, weekly):
    close = frame.Close
    rows = []
    for i in range(50, len(frame)-1):
        date = frame.index[i]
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
    OUT.mkdir(exist_ok=True)
    rows, errors = [], []
    for ticker in TICKERS:
        try:
            f = yf.download(ticker,start="2018-12-01",end=str(END.date()),auto_adjust=True,progress=False,threads=False,timeout=30)
            if isinstance(f.columns,pd.MultiIndex):
                f.columns = f.columns.get_level_values(0)
            f = f[["Open","High","Low","Close"]].dropna().sort_index()
            if f.empty:
                raise ValueError("empty history")
            if f.index.tz is not None:
                f.index = f.index.tz_localize(None)
            w = f.resample("W-FRI").agg({"Open":"first","High":"max","Low":"min","Close":"last"}).dropna()
            w = w[w.index < END]
            rows.extend(events(f,ticker,"1D",w))
            rows.extend(events(w,ticker,"1W",w))
            print(ticker, len(f), flush=True)
        except Exception as exc:
            errors.append({"ticker":ticker,"error":str(exc)})
    pd.DataFrame(errors,columns=["ticker","error"]).to_csv(OUT/"errors.csv",index=False)
    if not rows:
        raise SystemExit("No measurable signals")
    df = pd.DataFrame(rows)
    df.to_csv(OUT/"events.csv",index=False)
    df["win"] = df.net_return > 0
    df["weekly_aligned"] = df.weekly_aligned.fillna("N/A")
    summary = df.groupby(["timeframe","alert","weekly_aligned","horizon"]).agg(
        count=("win","size"),win_rate=("win","mean"),mean_net=("net_return","mean"),
        median_net=("net_return","median"),mean_mfe=("mfe","mean"),mean_mae=("mae","mean"))
    summary.to_csv(OUT/"summary.csv")
    print(summary.to_string())

if __name__ == "__main__":
    main()
