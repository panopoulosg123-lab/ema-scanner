"""Optional closed-bar signals kept apart from production confluence and scoring."""

import pandas as pd
from research.roblox_rule import signals
from strategy_settings import EMA, SETTINGS, EXTRAS, enabled
from telegram_hooks import current_bar


def extensions(f, ticker, market, end):
    f = f.loc[f.index < pd.Timestamp(end)]
    if f.empty:
        return []
    results = []

    def add(key, side, tf="1D", frame=f):
        if enabled(key):
            results.append(
                dict(
                    Ticker=ticker,
                    Market=market,
                    Timeframe=tf,
                    Direction="LONG" if side == 1 else "SHORT",
                    Date=str(frame.index[-1].date()),
                    Close=float(frame.Close.iloc[-1]),
                    Strategy=key,
                )
            )

    if enabled("roblox") or enabled("roblox_rsi"):
        # Match the canonical research warm-up and retain independent anchors.
        for row in signals(f.loc["2018-01-01":], ticker, market):
            if row["confirmed_at"] == f.index[-1]:
                add(
                    "roblox_rsi"
                    if row["strategy"] == "Roblox MACD + RSI"
                    else "roblox",
                    1,
                )
    if any(enabled(k) for k in EXTRAS if k.startswith(("ema_", "hook_"))):
        weekly = (
            f.resample("W-SUN")
            .agg(dict(Open="first", High="max", Low="min", Close="last"))
            .dropna()
        )
        for tf, frame in [
            ("1D", f),
            ("1W", weekly.loc[weekly.index < pd.Timestamp(end)]),
        ]:
            if len(frame) < 10:
                continue
            if any(enabled("ema_" + k) for k in EMA.values()):
                from backtest import indicators

                def alert(close):
                    result = indicators(
                        close.loc[
                            close.index > close.index[-1] - pd.DateOffset(years=3)
                        ]
                    )
                    return result.get("Alert") if result else None

                value = alert(frame.Close)
                if (
                    isinstance(value, str)
                    and value.startswith(("LONG ", "SHORT "))
                    and value != alert(frame.Close.iloc[:-1])
                ):
                    direction, name = value.split(" ", 1)
                    add("ema_" + EMA[name], 1 if direction == "LONG" else -1, tf, frame)
            add_hooks(frame, tf, add)
    if enabled("breakout_hook_ma"):
        from structure_reversal import reversals
        from macd_mtf import macd

        for e in reversals(f):
            if e["stage"] != "BREAKOUT" or pd.Timestamp(e["date"]) != f.index[-1]:
                continue
            s = 1 if e["direction"] == "LONG" else -1
            g = macd(f)
            sma = f.Close.rolling(200).mean().iloc[-1]
            if (
                s * g.h.iloc[-3] > s * g.h.iloc[-2] > 0
                and s * g.h.iloc[-1] > s * g.h.iloc[-2]
                and s * g.m.iloc[-1] > 0
                and all(
                    s * (f.Close.ewm(span=n, adjust=False).mean().iloc[-1] - sma) > 0
                    for n in (8, 21)
                )
            ):
                add("breakout_hook_ma", s)
    if any(enabled(k) for k in EXTRAS if k.startswith("wave_")):
        from wave3_research import averages, structure

        d = averages(f)
        for span in (2, 3, 5, 8):
            if not any(enabled(k) for k in EXTRAS if k.startswith(f"wave_{span}_")):
                continue
            seen = set()
            for i, q in enumerate(structure(f, span)):
                if not q or i < 200:
                    continue
                z, a, b, s, _, _, known = q
                price = f.Close.iloc[i]
                if i - known > 15 or s * (price - b[2]) <= 0:
                    continue
                x = d.iloc[i]
                checks = dict(
                    confirmed=i == known,
                    ema=s * (price - x.e8) > 0
                    and s * (x.e8 - d.e8.iloc[i - 1]) > 0
                    and s * (x.e8 - x.e21) > 0,
                    break3=s * (price - (x.break_high if s == 1 else x.break_low)) > 0,
                    wave1=s * (price - a[2]) > 0,
                )
                for name, ok in checks.items():
                    key = (z[1], a[1], b[1], name)
                    if ok and key not in seen:
                        seen.add(key)
                        if i == len(f) - 1:
                            add(f"wave_{span}_{name}", s)
    return results


def add_hooks(frame, tf, add):
    if not any(enabled(k) for k in EXTRAS if k.startswith("hook_")):
        return
    from macd_hook_backtest import hooks
    from wave3_research import averages

    d = averages(frame)
    for (arm, side), mask in hooks(d["hist"], d.macd, d.atr).items():
        if mask[-1]:
            add("hook_" + arm, side, tf, frame)


def h4_extensions(frame, ticker, market):
    rows = []

    def add(key, side, tf, f):
        if enabled(key):
            rows.append(
                dict(
                    Ticker=ticker,
                    Market=market,
                    Timeframe=tf,
                    Direction="LONG" if side == 1 else "SHORT",
                    Date=str(f.index[-1]),
                    Close=float(f.Close.iloc[-1]),
                    Strategy=key,
                )
            )

    add_hooks(frame, "H4", add)
    return rows


def notify_extensions(data, sent, now, deliver, save):
    # One receipt per symbol, side, timeframe, bar and variant. Bundle siblings.
    batches = {}
    for r in data.get("extensions", []):
        key = r["Strategy"]
        if key not in EXTRAS or SETTINGS[key] != "telegram":
            continue
        tf = r["Timeframe"]
        if tf not in (("1D", "1W") if data["timeframe"] == "1D" else ("H4",)):
            raise ValueError("wrong extension timeframe")
        stamp = current_bar(tf, r["Date"], now)
        if not stamp:
            continue
        ident = "|".join([r["Ticker"], tf, r["Direction"], stamp])
        receipt = "v4|" + key + "|" + ident
        if receipt not in sent:
            batches.setdefault(ident, {})[receipt] = key
    for ident, entries in batches.items():
        deliver(
            "EMA Scanner • Έρευνα • "
            + " · ".join(ident.split("|"))
            + "\n"
            + ", ".join(entries.values())
        )
        sent.update({k: now.isoformat() for k in entries})
        save()
