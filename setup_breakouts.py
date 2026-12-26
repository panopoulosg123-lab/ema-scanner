"""First close outside the range of a setup during the next five bars."""

from daily_squeeze import _scan
from strategy_settings import enabled


def first_break(f, i):
    closes = f.Close.iloc[i + 1 :]
    high, low = f.High.iloc[i], f.Low.iloc[i]
    if ((closes.iloc[:-1] > high) | (closes.iloc[:-1] < low)).any():
        return None
    if closes.iloc[-1] > high:
        return "LONG"
    if closes.iloc[-1] < low:
        return "SHORT"


ACC_BREAKS = {
    "accumulation_18": "1.7 Διάσπαση από 1.8",
    "accumulation_19": "1.7 Διάσπαση από 1.9",
}


def accumulation_breakouts(f, ticker, market):
    """Reuse the original classifiers at each setup close. Group overlapping levels."""
    from accumulation import replay
    groups = {}
    for i in range(max(49, len(f)-6), len(f)-1):
        side = first_break(f, i)
        if not side:
            continue
        level = f.High.iloc[i] if side == "LONG" else f.Low.iloc[i]
        for event in replay(f.iloc[:i+1], ticker, market, latest=True):
            source = event["Strategy"]
            groups.setdefault((source, side), []).append(f"{event['Date']} ({level:.7g})")
    for (source, side), setups in groups.items():
        yield dict(Strategy=ACC_BREAKS[source], Source=source, Ticker=ticker,
                   Market=market, Date=str(f.index[-1].date()), Direction=side,
                   Close=float(f.Close.iloc[-1]), Setup=", ".join(setups))


def breakouts(f, ticker, market, tf):
    from wave3_research import averages
    from ema_synod import detect

    results = []
    if len(f) < 22:
        return results
    daily = tf == "1D" and enabled("synod")
    if daily:
        d = averages(f).tail(17)
        history = list(
            zip(
                d[["e8", "e21", "e50", "e200"]].itertuples(index=False, name=None),
                f.Close.tail(17),
            )
        )
    for i in range(max(20, len(f) - 6), len(f) - 1):
        side = first_break(f, i)
        if not side:
            continue
        date = str(f.index[i])
        kinds = []
        if enabled("squeeze_" + tf) and _scan(f.iloc[: i + 1], ticker, market, date):
            kinds.append("Squeeze")
        j = i - len(f) + 17
        if daily and i >= 21:
            for event in detect(history[j - 11 : j + 1]):
                kinds.append("EMA Synod Tangled" if event.get("variant")=="tangled" else "EMA Synod")
        for k in kinds:
            results.append(
                dict(
                    Strategy=k + " · διάσπαση",
                    Ticker=ticker,
                    Market=market,
                    Date=str(f.index[-1]),
                    Direction=side,
                    Setup=date,
                )
            )
    if tf == "1D" and any(enabled(key) for key in ACC_BREAKS):
        results.extend(accumulation_breakouts(f, ticker, market))
    return results
