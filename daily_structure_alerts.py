"""Daily-only reversal alerts, independent of MTF and Elliott filters."""
import json
from pathlib import Path
import pandas as pd
from scanner_catalog import observation, publish
import yfinance as yf
from structure_reversal import reversals

def notify_daily_structure(sent, now, send, save):
    universe = json.loads(Path("official_universe.json").read_text())
    checked = 0
    observations=[]
    for row in universe:
        symbol = row["ticker"]
        try:
            f = yf.Ticker(symbol).history(period="2y", interval="1d", auto_adjust=True)
            if f.empty:
                continue
            # Exclude current local date: never evaluate an unfinished daily candle.
            local = pd.Timestamp(now).tz_convert(f.index.tz)
            f = f[f.index.date < local.date()].sort_index()
            if len(f)<40 or (local.date()-f.index[-1].date()).days>4:
                continue
            events = reversals(f)
            checked += 1
        except Exception as exc:
            print("DAILY_STRUCTURE_ERROR", symbol, type(exc).__name__, flush=True)
            continue
        for event in events:
            if pd.Timestamp(event["date"]) != f.index[-1]:
                continue
            observations.append(observation(row,"structure",event,event["stage"]))
            key = "|".join(("structure-1D", symbol, event["direction"], event["stage"], event["date"]))
            if key in sent:
                continue
            send(f"Price Action + MACD divergence • 1D • {event['direction']} • {symbol}\n"
                 f"{event['stage']} | {f.index[-1].date()} | Level: {event['level']:.7g} | Close: {event['price']:.7g}")
            sent[key] = f.index[-1].date().isoformat()
            save()
    print("DAILY_STRUCTURE_CHECKED", checked, "of", len(universe), flush=True)
    publish("structure",now,checked,len(universe),observations)
    if not checked:
        raise RuntimeError("No daily structure symbols evaluated")
