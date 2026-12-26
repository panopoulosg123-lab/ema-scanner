"""Daily-only reversal alerts, independent of MTF and Elliott filters."""
import json
from pathlib import Path
import pandas as pd
from scanner_catalog import observation, publish
import yfinance as yf
from structure_reversal import reversals
from daily_context import indicators, continuations, assessment, message, CONTINUATIONS, NAMES
from strategy_settings import enabled


def recent(f):
    d = indicators(f)
    events = reversals(f) if enabled("structure") else []
    if any(enabled(k) for k in CONTINUATIONS):
        events.extend(e for e in continuations(f, d) if enabled(e["strategy"]))
    for e in events:
        start = f.index.get_loc(pd.Timestamp(e["date"]))
        if len(f) - start > 20:
            continue
        ctx = assessment(f, d, e, len(f)-1)
        ctx["Age"] = len(f)-1-start
        yield e, ctx


def notify_daily_structure(sent, now, send, save):
    universe = json.loads(Path("official_universe.json").read_text())
    checked = 0
    from telegram_groups import deliver_groups
    entries=[]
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
            events = list(recent(f))
            checked += 1
        except Exception as exc:
            print("DAILY_STRUCTURE_ERROR", symbol, type(exc).__name__, flush=True)
            continue
        for event, ctx in events:
            strategy = event.get("strategy", "structure")
            item = observation(row, strategy, event, event["stage"])
            item.pop("Price")
            observations.append(dict(item, **ctx))
            if ctx["Age"]:
                continue
            key = "|".join((strategy+"-1D", symbol, event["direction"], event["stage"], event["date"]))
            # Older receipts keep their original identifiers during migration.
            previous = key.replace("_continuation-1D|", "_pullback-1D|", 1)
            if key in sent or previous in sent:
                continue
            entries.append((NAMES.get(strategy,strategy)+" • 1D • "+event["direction"],key,message(symbol,event,ctx)))
    deliver_groups(entries,sent,now,send,save)
    print("DAILY_STRUCTURE_CHECKED", checked, "of", len(universe), flush=True)
    publish("structure",now,checked,len(universe),observations)
    if not checked:
        raise RuntimeError("No daily structure symbols evaluated")
