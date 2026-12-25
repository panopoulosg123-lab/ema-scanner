"""Causal daily EMA/Wave 3 adapter; run from repository root."""

import pandas as pd
from backtest import indicators
from research.unified_backtest_metrics import evaluate, START, END


def signals(frame, asset, group):
    close = frame.Close
    previous = None
    for i in range(50, len(frame)):
        date = frame.index[i]
        if not START <= str(date)[:10] < END:
            continue
        history = close.iloc[: i + 1]
        history = history[history.index > date - pd.DateOffset(years=3)]
        result = indicators(history)
        alert = result.get("Alert") if result else None
        if isinstance(alert, str) and alert.startswith(("LONG ", "SHORT ")):
            if alert != previous:
                yield dict(
                    confirmed_at=date,
                    direction=1 if alert.startswith("LONG ") else -1,
                    asset=asset,
                    group=group,
                    strategy=alert.split(" ", 1)[1],
                    timeframe="1D",
                )
        previous = alert


def run(frame, asset, group, cost_bps):
    return evaluate(frame, signals(frame, asset, group), cost_bps=cost_bps)
