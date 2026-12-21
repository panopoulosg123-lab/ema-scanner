import json
from pathlib import Path
import pandas as pd
import yfinance as yf
from structure_reversal import reversals
from macd_mtf import macd

START = pd.Timestamp("2021-12-21")
END = pd.Timestamp("2026-12-21")
OUT = Path("backtest_structure")
OUT.mkdir(exist_ok=True)
rows, coverage = [], []
universe = json.loads(Path("official_universe.json").read_text())
for item in universe:
    if item["market"] not in ("US Stocks", "Greek Stocks"):
        continue
    ticker = item["ticker"]
    try:
        f = yf.Ticker(ticker).history(start="2020-12-21", end=END.strftime("%Y-%m-%d"), auto_adjust=True)
        if f.empty:
            raise ValueError("no data")
        f.index = f.index.tz_localize(None).normalize()
        f = f.sort_index().dropna(subset=["Open","High","Low","Close"])
        f = f[~f.index.duplicated()]
        m = macd(f)
        ema8 = f.Close.ewm(span=8,adjust=False).mean()
        ema21 = f.Close.ewm(span=21,adjust=False).mean()
        sma200 = f.Close.rolling(200).mean()
        for e in reversals(f):
            d = pd.Timestamp(e["date"])
            if d < START or d >= END:
                continue
            i = f.index.get_loc(d)
            s = 1 if e["direction"]=="LONG" else -1
            hook = i>=2 and s*m.h.iloc[i-2]>s*m.h.iloc[i-1]>0 and s*m.h.iloc[i]>s*m.h.iloc[i-1] and s*m.m.iloc[i]>0
            aligned = s*(ema8.iloc[i]-sma200.iloc[i])>0 and s*(ema21.iloc[i]-sma200.iloc[i])>0
            variants = [e["stage"]]
            if e["stage"]=="BREAKOUT" and hook and aligned:
                variants.append("BREAKOUT_HOOK_MA")
            for n in (5,10,20,60):
                if i+n>=len(f):
                    continue
                entry = f.Open.iloc[i+1]
                if entry<=0:
                    continue
                window = f.iloc[i+1:i+n+1]
                ret = s*(window.Close.iloc[-1]/entry-1)
                adverse = max(0, 1-window.Low.min()/entry) if s==1 else max(0,window.High.max()/entry-1)
                for variant in variants:
                    rows.append(dict(ticker=ticker,market=item["market"],date=d,direction=e["direction"],variant=variant,horizon=n,ret=ret,adverse=adverse))
        coverage.append(dict(ticker=ticker,market=item["market"],status="ok",first=str(f.index[0]),last=str(f.index[-1]),bars=len(f)))
    except Exception as exc:
        coverage.append(dict(ticker=ticker,market=item["market"],status=type(exc).__name__))
    pd.DataFrame(coverage).to_csv(OUT/"coverage.csv",index=False)
    pd.DataFrame(rows).to_csv(OUT/"events.csv",index=False)
if rows:
    a=pd.DataFrame(rows)
    a["win"]=a.ret>0
    a.groupby(["market","direction","variant","horizon"]).agg(n=("ret","size"),win_rate=("win","mean"),mean_return=("ret","mean"),median_return=("ret","median"),mean_adverse=("adverse","mean"),worst_adverse=("adverse","max")).to_csv(OUT/"summary.csv")
else:
    raise SystemExit("No measurable events")
