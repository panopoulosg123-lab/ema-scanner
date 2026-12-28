"""One persistent owner per timeframe. No look-ahead or portfolio gates."""

from collections import defaultdict
from pathlib import Path
import json
from hashlib import sha256
import pandas as pd

import confluence as cf
import squeeze_cycle as sq
import elliott_phases as ew
from hook25 import completed_periods
from strategy_settings import enabled
from historical_rules import BETA
from telegram_groups import deliver_groups
from telegram_hooks import current_bar

KEYS = ("confluence", "squeeze_cycle", "elliott_phases")


def stamp(tf, x):
    return pd.to_datetime(x, utc=True).isoformat() if tf == "H4" else str(x)[:10]


def replay(f, tf, latest=False):
    if len(f) < 2:
        return
    if enabled("squeeze_cycle") and enabled("squeeze_" + tf):
        ctx = None
        start = None
        for i, (length, events, pending) in enumerate(
            sq.replay(f.Close.to_numpy(), sq.inside(f).to_numpy())
        ):
            previous_start = start
            if length == 5:
                start = i - 4
            if latest and i != len(f) - 1:
                continue
            if ctx is None and events:
                ctx = sq.context(f)
            rows = []
            for stage, side, lo, hi, n in events:
                detail = sq.detail(
                    f, ctx, i, previous_start if stage == "Reset" else start
                )
                rows.append(
                    dict(
                        Strategy="squeeze_cycle",
                        Stage=stage,
                        Direction=side,
                        Low=float(lo),
                        High=float(hi),
                        Width=float(hi - lo),
                        Length=n,
                        **detail,
                    )
                )
            yield i, dict(
                length=length, watch=bool(pending and not pending["confirmed"])
            ), rows
    if enabled("elliott_phases"):
        for i, event in ew.events(f, latest):
            yield i, {}, [dict(Strategy="elliott_phases", **event)]


def collect(f, t, m, route, end=None):
    if route == "1D":
        f = f.loc[f.index < pd.Timestamp(end)]
    frames = {route: f}
    if route == "1D":
        frames.update({tf: completed_periods(f, end, tf) for tf in ("1W", "1M")})
    data = {}
    for tf, bars in reversed(list(frames.items())):
        if len(bars) < 2:
            continue
        labels = [stamp(tf, x) for x in bars.index[-10:]]
        state = dict(bars=labels, market=m, events=[], length=0, watch=False)
        for i, info, rows in replay(bars, tf, True):
            state.update(info)
            state["events"].extend(rows)
        if tf == "1D" and len(bars) >= 200:
            from daily_structure_alerts import recent

            state["extra_votes"] = []
            state["invalidated"] = {}
            for event, ctx in recent(bars):
                k = event.get("strategy", "structure")
                if ctx["Status"] == "INVALIDATED":
                    state["invalidated"].setdefault(family(k), []).append(
                        str(event["date"])[:10]
                    )
                elif not ctx["Age"]:
                    state["extra_votes"].append(
                        vote(k, event["direction"], event["stage"])
                    )
        data[tf] = state
    return data


def family(k):
    if k.startswith("EMA MATCH"):
        return "EMA MATCH"
    if k.startswith(("accumulation", "1.7", "EMA Synod", "synod")):
        return "Accumulation"
    if k.endswith("_continuation") and k in (
        "bullish_continuation",
        "bearish_continuation",
    ):
        return "Continuation"
    if k == "ema_expansion":
        return "Expansion"
    if k.startswith(("elliott", "wave", "degree")):
        return "Elliott"
    if k.startswith(("hook", "macd25", "roblox26_hook")):
        return "Hook"
    if k.startswith("roblox"):
        return "ROBLOX"
    if k in ("structure", "divergence"):
        return "Structure"
    if k in BETA:
        return "Structure Beta"
    if k.startswith("FX "):
        return "Forex"
    return {
        "squeeze_cycle": "Squeeze",
        "classic": "Classic",
        "swing": "Swing",
        "hidden": "Hidden",
        "fractal": "Fractal",
        "ema3": "Fractal",
    }.get(k)


def vote(k, side, stage=""):
    group = family(k)
    if not group or side not in cf.SIDES or k == "roblox_rsi":
        return
    if k == "squeeze_cycle":
        if stage in ("False Breakout", "Reset"):
            side = "CANCEL"
        elif stage != "Confirmed":
            return
    if k == "roblox26_false_breakout":
        side = "STOP"
    return group, side, k + (" " + stage if stage else "")


def inputs(data):
    from extra_signals import supplemental

    for key in ("extensions", "indications"):
        yield from data.get(key, [])
    yield from supplemental(data)
    for r in data.get("opportunities", []):
        yield dict(r, Strategy="hook")
    for r in data.get("ema_synods", []):
        yield dict(
            Ticker=r["ticker"], Date=r["date"], Strategy="synod", Direction=r["bias"]
        )
    for r in data["rows"]:
        q = r.get("Signal")
        if q:
            yield dict(
                Ticker=r["Ticker"],
                Date=q["date"],
                Strategy="elliott",
                Direction=q["direction"],
            )


def read(path):
    return json.loads(path.read_text()) if path.exists() else {}


def merge(data, parts, target):
    target = Path(target)
    route = data["timeframe"]
    peer = read(target.with_name("latest_h4.json" if route == "1D" else "latest.json"))
    old = read(target)
    book = old.get("system_book", {})
    other = peer.get("system_book", {})
    incoming = {t: v for p in parts for t, v in p.get("system", {}).items()}
    incomplete = [
        dict(ticker=t, reason="Missing closed " + route + " bars")
        for t, v in incoming.items()
        if route not in v
    ]
    incoming = {t: v for t, v in incoming.items() if route in v}
    coverage = {
        tf: sum(tf in v for v in incoming.values())
        for tf in (("H4",) if route == "H4" else ("1D", "1W", "1M"))
    }
    alerts = []
    data.update(
        system_book=book,
        system_events=alerts,
        system_active=[],
        system_checked=len(incoming),
        system_coverage=coverage,
        system_errors=incomplete
        + [e for p in parts for e in p.get("system_errors", [])],
    )
    hits = defaultdict(list)
    for r in inputs(data):
        tf = r.get("Timeframe", route)
        t = r["Ticker"]
        if tf not in incoming.get(t, {}):
            continue
        date = stamp(tf, r["Date"])
        bars = incoming[t][tf]["bars"]
        if date != bars[-1]:
            if not (
                tf == "1W"
                and r["Strategy"].startswith("EMA MATCH")
                and pd.Timestamp(date) + pd.Timedelta(days=2) == pd.Timestamp(bars[-1])
            ):
                continue
        v = vote(r["Strategy"], r["Direction"])
        if v:
            hits[t, tf].append(v)
    if route == "1D":
        for r in read(target.with_name("latest_divergence.json")).get("rows", []):
            t = r["Ticker"]
            if (
                t in incoming
                and "1D" in incoming[t]
                and stamp("1D", r["Date"]) == incoming[t]["1D"]["bars"][-1]
            ):
                v = vote("divergence", r["Direction"], r["Stage"])
                if v:
                    hits[t, "1D"].append(v)
    for t, frames in incoming.items():
        if route not in frames:
            continue
        owned = book.setdefault(t, {})
        before = {**other.get(t, {}), **owned}
        old_sequence = owned.get(route, {}).get("sequence", [])

        def emit(tf, row):
            alerts.append(
                dict(
                    Ticker=t,
                    Market=frames[route]["market"],
                    Timeframe=tf,
                    Date=frames[tf]["bars"][-1],
                    **row,
                )
            )

        def compare(prev, curr, tf, multi):
            if not enabled("confluence"):
                return
            a, b = cf.assess(prev, multi), cf.assess(curr, multi)
            diff = cf.changes(a, b, multi)
            title = cf.describe(b, multi)
            side = max(cf.SIDES, key=lambda s: len(b[s]))
            if len(b["LONG"]) == len(b["SHORT"]):
                side = "NEUTRAL"
            scope = "MTF" if multi else tf
            if title:
                data["system_active"].append(
                    dict(
                        Ticker=t,
                        Scope=scope,
                        Text=title,
                        Count=max(map(len, b.values())),
                        Frames=list(curr),
                        Direction=side,
                    )
                )
            if diff:
                emit(
                    tf,
                    dict(
                        Strategy="confluence",
                        Stage=scope + " • " + ", ".join(diff),
                        Direction=side,
                        Text=title or cf.describe(a, multi),
                    ),
                )

        for tf, state in frames.items():
            previous = owned.get(tf, {})
            if previous and previous["bars"][-1] > state["bars"][-1]:
                continue
            events = hits[t, tf]
            for row in state.pop("events"):
                emit(tf, row)
                v = vote(row["Strategy"], row["Direction"], row["Stage"])
                if v:
                    events.append(v)
            events.extend(state.pop("extra_votes", []))
            invalid = state.pop("invalidated", {})
            valid = {
                k: v
                for k, v in previous.get("votes", {}).items()
                if v["date"] not in invalid.get(k, [])
            }
            state["votes"] = cf.advance(valid, state["bars"], events)
            owned[tf] = state
            compare({tf: previous} if previous else {}, {tf: state}, tf, False)
        after = {**other.get(t, {}), **owned}
        # Higher degree context, independent of order of processing shards.
        for tf in frames:
            if tf not in owned:
                continue
            owned[tf]["elliott_context"] = {
                name: after[name]["votes"]["Elliott"]["sides"]
                for name in ("1M", "1W", "1D", "H4")
                if name in after
                and "Elliott" in after[name]["votes"]
                and after[name]["votes"]["Elliott"]["date"]
                in after[name]["bars"][-cf.FRAMES[name] :]
            }

        compare(before, after, route, True)

        def compressed(states):
            return [tf for tf in cf.FRAMES if states.get(tf, {}).get("length", 0) >= 5]

        active = compressed(after)
        # Keep the activation order across independently published H4 and daily jobs.
        sequence = max(
            [old_sequence]
            + [state.get("sequence", []) for state in other.get(t, {}).values()],
            key=len,
        )
        sequence = [tf for tf in sequence if tf in active]
        if sequence != list(cf.FRAMES)[: len(sequence)]:
            sequence = []
        started = [tf for tf in active if tf not in compressed(before)]
        if (
            len(started) == 1
            and (sequence + [started[0]]) == list(cf.FRAMES)[: len(sequence) + 1]
        ):
            sequence.append(started[0])
        elif "H4" in started:
            sequence = ["H4"]
        owned[route]["sequence"] = sequence
        if (
            len(active) >= 2
            and active != compressed(before)
            and enabled("squeeze_cycle")
        ):
            emit(
                route,
                dict(
                    Strategy="squeeze_cycle",
                    Stage="MTF " + str(len(active)) + "/4",
                    Direction="NEUTRAL",
                    Text=" + ".join(active)
                    + (" • " + " → ".join(sequence) if len(sequence) > 1 else ""),
                ),
            )
    # Preserve transitions on a retry of the same bar after a partial delivery.
    # Delivery history is authoritative for already accepted groups.
    for event in old.get("system_events", []):
        tf = event["Timeframe"]
        if event["Strategy"] != "confluence" and not event["Stage"].startswith("MTF "):
            continue
        state = incoming.get(event["Ticker"], {}).get(tf)
        if state and state["bars"][-1] == event["Date"] and event not in alerts:
            alerts.append(event)
    print(
        "SYSTEM_SCAN",
        route,
        len(incoming),
        "errors",
        len(data["system_errors"]),
        "events",
        len(alerts),
        flush=True,
    )


def notify(data, sent, now, deliver, save):
    entries = []
    for r in data.get("system_events", []):
        tf, k, stage, d = r["Timeframe"], r["Strategy"], r["Stage"], r["Direction"]
        if not enabled(k) or not current_bar(tf, r["Date"], now):
            continue
        key = "|".join(("system-v1", k, r["Ticker"], tf, r["Date"], stage, d))
        text = r.get("Text", "")
        if "Low" in r:
            text = f'{r["Length"]} • {r["Low"]:.6g}–{r["High"]:.6g} • MACD {r["MACD"]:.4g} {r["Cross"]} • Hist {r["Histogram"]:.4g} • {r["Order"]}'
        if k == "elliott_phases":
            text = " ".join(
                str(r[x])
                for x in ("Origin", "Momentum", "Level", "Divergences", "Extensions")
                if x in r
            )
        if k == "confluence":
            text = stage + " • " + text
            stage = "Μεταβολές"
        entries.append(
            (
                f"{k} • {tf} • {d} • {stage}",
                key,
                r["Ticker"] + " " + r["Date"] + " " + text,
            )
        )
    start = len(sent)
    deliver_groups(entries, sent, now, deliver, save)
    print("SYSTEM_TELEGRAM_ACCEPTED_KEYS", len(sent) - start, flush=True)


def digest(data, folder, sent, now, deliver, save):
    if "daily-summary|" + now.date().isoformat() in sent:
        return
    entries = []
    peer = read(folder / "latest_h4.json")
    rows = []
    for snap in (data, peer):
        if not snap:
            continue
        age = pd.Timestamp(now) - pd.Timestamp(snap["updated_at"])
        if not pd.Timedelta(0) <= age <= pd.Timedelta(hours=8 if snap is peer else 30):
            continue
        for r in snap.get("system_active", []):
            if snap is peer and r["Scope"] == "MTF":
                continue
            rows.append((r["Ticker"], r["Scope"], r["Text"], r["Count"]))
        for r in snap.get("system_events", []):
            if r["Strategy"] == "confluence" and any(
                w in r["Stage"] for w in ("εξασθένηση", "Λήξη", "Επίλυση")
            ):
                rows.append(
                    (r["Ticker"], r["Timeframe"], r["Stage"] + " " + r["Text"], 0)
                )

    def priority(row):
        t, tf, text, count = row
        return ("4/4" not in text, "1M/" not in text, "1W/" not in text, -count, t, tf)

    day = now.date().isoformat()
    for t, tf, text, count in sorted(rows, key=priority):
        entries.append(
            (
                "Confluence • " + day,
                f"summary-cf|{day}|{t}|{tf}|{sha256(text.encode()).hexdigest()}",
                f"{t} {tf} {text}",
            )
        )
    deliver_groups(entries, sent, now, deliver, save, ordered=True)
