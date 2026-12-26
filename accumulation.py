"""Daily 1.8 and 1.9. Shared causal calculations for production and replay."""
from math import isfinite
from strategy_settings import enabled

LABELS = {
    "accumulation_18": "1.8 Συσσώρευση EMA8/21 και SMA50",
    "accumulation_19": "1.9 Συσσώρευση EMA8/21 με φίλτρο SMA50",
}


def classify(values, slopes, close):
    if not all(isfinite(x) and x > 0 for x in (*values, close)):
        return
    sma = values[2]
    for key, n in (("accumulation_18", 3), ("accumulation_19", 2)):
        if not enabled(key) or not all(isfinite(s) and abs(s) <= .10 + 1e-12 for s in slopes[:n]):
            continue
        low, high = min(values[:n]), max(values[:n])
        gap = 200 * (high - low) / (high + low)
        if gap > .50 + 1e-12:
            continue
        side = "LONG" if close > high else "SHORT" if close < low else "NEUTRAL"
        if n == 2:
            if low <= sma <= high or (side == "LONG" and sma > high) or (side == "SHORT" and sma < low):
                continue
        yield dict(Strategy=key, Direction=side, Gap=gap, Close=close,
                   EMA8=values[0], EMA21=values[1], SMA50=sma,
                   **{name: slope for name, slope in zip(("Slope8","Slope21","Slope50"), slopes[:n])})


def replay(frame, ticker, market, *, latest=False):
    """Supply completed daily bars. Emit all eligible closes, including consecutive ones."""
    from wave3_research import averages
    ma = averages(frame)[["e8","e21","e50"]]
    if latest:
        ma = ma.tail(11)
    slopes = ma.pct_change(fill_method=None).rolling(10).mean() * 100
    if latest:
        ma, slopes = ma.tail(1), slopes.tail(1)
    for (date, *values), rates in zip(ma.itertuples(name=None), slopes.itertuples(index=False,name=None)):
        for event in classify(values, rates, float(frame.at[date, "Close"])):
            yield dict(event, Timeframe="1D", Ticker=ticker, Market=market, Date=str(date.date()))
