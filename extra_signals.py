"""Optional closed-bar signals kept apart from production confluence and scoring."""

import pandas as pd
import hook25
from research.roblox_rsi import detail as rsi_detail
from research.roblox_rule import signals, frames as roblox_frames, LABELS as ROBLOX
from strategy_settings import EMA, SETTINGS, EXTRAS, enabled
from telegram_hooks import current_bar
from wave_degree import LABELS as DEGREE_LABELS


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

    from wave_degree import KEYS, events as degree_events
    if any(enabled(k) for k in KEYS):
        for i, side, key in degree_events(f):
            if i == len(f) - 1:
                add(key, side)

    from wave3_daily import STAGES, events
    if any(enabled(k) for k in STAGES):
        for i, side, key in events(f):
            if i == len(f) - 1:
                add(key, side)

    if any(enabled(k) for k in (*ROBLOX, "roblox_rsi")):
        extra = [tf for tf in ("1W", "1M") if enabled("roblox_"+tf)]
        for tf, bars in roblox_frames(f, end, extra):
            for row in signals(bars, ticker, market, tf=tf):
                key = row["key"]
                if row["confirmed_at"] != bars.index[-1] or not enabled(key):
                    continue
                add(key, row["direction"], tf, bars)
                results[-1].update(Stage=ROBLOX[key], **row["details"])
                if enabled("roblox_rsi"):
                    results[-1].update(row["rsi"])
                    results.append(dict(results[-1], Strategy="roblox_rsi", Parent=key))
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
    if any(enabled(k) for k in hook25.LABELS):
        add_hook25(f, "1D", add, results)
        for tf in ("1W", "1M"):
            add_hook25(hook25.completed_periods(f, end, tf), tf, add, results)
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


def add_hook25(frame, tf, add, rows):
    for i, side, key, divergence, level, origin in hook25.signals(frame):
        if i == len(frame)-1 and enabled(key):
            add(key, side, tf, frame)
            stamp = frame.index[origin]
            rows[-1].update(Divergence=divergence, Level=level,
                            ReferenceDate=str(stamp if tf == "H4" else stamp.date()),
                            **hook25.context(frame))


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
    if any(enabled(k) for k in hook25.LABELS):
        add_hook25(frame, "H4", add, rows)
    return rows


def supplemental(data):
    from historical_rules import proximity
    if data.get("timeframe") == "1D":
        for row in data.get("accumulations", []):
            if enabled(row["Strategy"]):
                yield row
    for r in data.get("legacy_hits", []):
        key = "forex_tests" if r["Strategy"].startswith("FX ") else "structure_beta"
        if enabled(key):
            yield dict(r, Timeframe="1D")
    for r in data.get("setup_breakouts", []):
        key = "synod" if r["Strategy"].startswith("EMA") else "squeeze_" + data["timeframe"]
        if r.get("Source"):
            key = r["Source"]
        if enabled(key):
            yield dict(r, Timeframe=data["timeframe"])
    for r in data.get("profiles", []):
        tf = r["Timeframe"].split()[0]
        if not enabled("ema_legacy_h4" if tf=="H4" else "ema_original"):
            continue
        status = proximity(r["Distance"])
        if status != "OUT":
            yield dict(r, Strategy="EMA " + status + " • " + r["Timeframe"], Timeframe=tf)


def notify_extensions(data, sent, now, deliver, save):
    from telegram_groups import deliver_groups
    from accumulation import LABELS
    entries = []
    for r in data.get("extensions", []):
        key = r["Strategy"]
        if key not in EXTRAS or SETTINGS[key] != "telegram":
            continue
        if key == "roblox_rsi" and "Parent" in r:
            key = r["Parent"]
            if SETTINGS[key] == "telegram":
                continue  # The parent message already includes both comparisons.
        tf = r["Timeframe"]
        if key in ROBLOX and tf in ("1W","1M") and not enabled("roblox_"+tf):
            continue
        daily_frames = ("1D", "1W", "1M") if key in hook25.LABELS or key in ROBLOX else ("1D", "1W")
        if tf not in (daily_frames if data["timeframe"] == "1D" else ("H4",)):
            raise ValueError("wrong extension timeframe")
        stamp = current_bar(tf, r["Date"], now)
        if stamp:
            side = r["Direction"]
            receipt = "|".join(["v4", key, r["Ticker"], tf, side, stamp])
            price = f" • {r['Close']:.7g}" if "Close" in r else ""
            if key in ROBLOX and "Stage" in r:
                if "RSI14" in r and SETTINGS["roblox_rsi"] == "telegram":
                    price += rsi_detail(r)
                if "Level" in r:
                    price += f" • επίπεδο {r['Level']:.7g} ({r['Reference']})"
                if "Attempt" in r:
                    price += f" • προσπάθεια {r['Attempt']}η"
                entries.append((f"{ROBLOX[key]} • {tf} • {side} • {stamp}", receipt, r["Ticker"] + price))
                continue
            entries.append((f"{DEGREE_LABELS.get(key, hook25.LABELS.get(key, key))} • {tf} • {side} • {stamp}", receipt, r["Ticker"] + price + (hook25.detail(r) if key in hook25.LABELS else "")))
    for r in supplemental(data):
        tf = r["Timeframe"]
        raw = r["Date"] if tf=="H4" else r["Date"][:10]
        # The original weekly EMA profile closes Friday, unlike Sunday hooks.
        stamp = current_bar("1D" if tf=="1W" else tf, raw, now)
        if not stamp:
            continue
        name, side = r["Strategy"], r["Direction"]
        receipt = "|".join(["setup", name, r["Ticker"], tf, side, stamp])
        detail = f" • {r['Distance']:.3f}%" if "Distance" in r else ""
        if name in LABELS:
            name = LABELS[name]
            detail = (f" • κλείσιμο {r['Close']:.7g} • εύρος {r['Gap']:.3f}%"
                      f" • EMA8/21 {r['EMA8']:.7g}/{r['EMA21']:.7g} • SMA50 {r['SMA50']:.7g}")
        if "Setup" in r:
            if r.get("Source"):
                detail += f" • κλείσιμο {r['Close']:.7g} • ημερομηνίες και επίπεδα " + r["Setup"]
            else:
                detail += " • αρχικό κερί " + r["Setup"]
        entries.append((f"{name} • {tf} • {side} • {stamp}", receipt, r["Ticker"] + detail))
    deliver_groups(entries, sent, now, deliver, save)
