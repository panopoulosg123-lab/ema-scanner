"""One morning overview of distinct signals in the latest available scans."""
import json
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from extra_signals import supplemental
from accumulation import LABELS
from wave_degree import LABELS as DEGREE_LABELS
from hook25 import LABELS as HOOK25_LABELS
from research.roblox_rule import LABELS as ROBLOX_LABELS
from daily_context import NAMES
from scanner_catalog import FEEDS, frames
from strategy_settings import EXTRAS, CHAMPIONS, enabled
from historical_rules import BETA, FX


def section(data, tf):
    daily = tf == "1D"
    keys = set(CHAMPIONS) | {"combinations", "hook_"+tf, "squeeze_"+tf}
    if daily:
        keys.update(LABELS)
    keys.update(k for k in EXTRAS if tf in frames(k))
    keys.update(("classic","hook_1W","synod","ema_original") if daily else
                ("ema_legacy_h4","swing","hidden","fractal","ema3"))
    counts = defaultdict(set)
    for k in keys:
        if enabled(k):
            counts[k]
            if daily and k in EXTRAS and "1W" in frames(k):
                counts[k+" 1W"]
                if "1M" in frames(k):
                    counts[k+" 1M"]
    if daily:
        from setup_breakouts import ACC_BREAKS
        for key, name in ACC_BREAKS.items():
            if enabled(key):
                counts[name]
        if enabled("synod"):
            counts["synod_tangled"]
            counts["EMA Synod Tangled · διάσπαση"]
        if enabled("structure_beta"):
            for name in BETA:
                counts[name]
        if enabled("forex_tests"):
            for name in FX:
                counts["FX "+name]
    for name in (["Squeeze","EMA Synod"] if daily else ["Squeeze"]):
        if enabled("synod" if name=="EMA Synod" else "squeeze_"+tf):
            counts[name+" · διάσπαση"]

    def add(key, row):
        counts[key].add((row["Ticker"],row["Date"],row["Direction"],row.get("Timeframe",tf),row.get("Parent")))

    for row in data["rows"]:
        s = row.get("Signal")
        if s and s["status"]=="pending_next_open":
            counts[f"champion_{row['Market']}_{s['direction']}"].add(row["Ticker"])
    for row in data.get("extensions", []) + data.get("indications", []):
        if row["Strategy"] in keys and enabled(row["Strategy"]):
            suffix = " "+row["Timeframe"] if row.get("Timeframe") in ("1W","1M") else ""
            add(row["Strategy"]+suffix, row)
    for row in data.get("opportunities", []):
        add("hook_"+row["Timeframe"], row)
    for row in data.get("combinations", []):
        add("combinations", row)
    for row in supplemental(data):
        add(("ema_original" if daily else "ema_legacy_h4") if "Distance" in row else row["Strategy"], row)
    for row in data.get("ema_synods", []):
        if row["size"] != 3:
            continue
        counts["synod_tangled" if row.get("variant")=="tangled" else "synod"].add((row["ticker"],row["size"],row["date"]))
    for row in data.get("squeeze_on", []):
        counts["squeeze_"+tf].add((row["ticker"],row["date"]))
    return {key:len(rows) for key,rows in counts.items()}


def report(data, sent, now, deliver, save, folder=Path("data")):
    day = now.date().isoformat()
    key = "daily-summary|" + day
    if "system_events" in data and enabled("confluence"):
        from system_scan import digest
        digest(data,folder,sent,now,deliver,save)
    if key in sent:
        return
    lines = [f"📊 Ημερήσια αναφορά • {day} UTC",
             "Σήματα τελευταίας σάρωσης ανά ροή. H4 ανά παρτίδα. Continuation και δομή μόνο στο τελευταίο κερί."]
    for name in ("1D", "H4", *FEEDS):
        if name == "1D":
            snap = data
        else:
            path = folder / f"latest_{name.lower()}.json"
            snap = json.loads(path.read_text()) if path.exists() else None
        if not snap:
            lines.append(f"{name} • χωρίς δεδομένα")
            continue
        stamp = datetime.fromisoformat(snap["updated_at"])
        title = f"\n{name} • {stamp:%d/%m %H:%M} UTC"
        if not timedelta(0) <= now-stamp <= timedelta(hours=8 if name=="H4" else 30):
            lines.append(title+" • παλιά δεδομένα")
            continue
        if name in FEEDS:
            checked, total = snap["checked"], snap["total"]
            counts = {k:sum(r["Strategy"]==k and not r.get("Age") for r in snap["rows"])
                      for k in FEEDS[name] if enabled(k)}
        else:
            checked, total = snap["batch_successful"], snap["batch_total"]
            counts = section(snap,name)
            if "system_events" in snap:
                from system_scan import KEYS
                for k in KEYS:
                    if enabled(k):
                        counts[k]=sum(r["Strategy"]==k for r in snap["system_events"])
                coverage=snap.get("system_coverage",{name:snap["system_checked"]})
                title+=" • 3–5 " + " / ".join(f"{tf} {n}" for tf,n in coverage.items())
                if any(n<total for n in coverage.values()):
                    title+=" • ελλιπής έλεγχος ενοτήτων 3–5"
            else:
                title+=" • χωρίς σάρωση ενοτήτων 3–5"
        if checked < total or any(v for k,v in snap.items() if k.endswith("errors")):
            title += " • μερική κάλυψη"
        lines.append(f"{title} • {checked}/{total}")
        if name == "1D":
            for stage in sorted(set(ROBLOX_LABELS) | {"roblox_rsi"}):
                if stage not in counts:
                    continue
                label = ROBLOX_LABELS.get(stage, "ROBLOX RSI") if stage != "roblox" else stage
                summary = f"{label}  {counts.pop(stage)} (1D)"
                for tf in ("1W", "1M"):
                    value = counts.pop(stage+" "+tf, 0)
                    if not enabled("roblox_"+tf):
                        value = "off"
                    elif not snap.get("settings", {}).get("roblox_"+tf):
                        value = "—"
                    summary += f" · {tf} {value}"
                lines.append(summary)
        lines.extend(f"{LABELS.get(k,NAMES.get(k,DEGREE_LABELS.get(k,HOOK25_LABELS.get(k,ROBLOX_LABELS.get(k,k) if k!='roblox' else k))))}  {v}" for k,v in sorted(counts.items()))
    message = "\n".join(lines)
    if len(message.encode("utf-16-le")) > 8192:
        raise ValueError("Daily report exceeds Telegram limit")
    deliver(message)
    sent[key] = now.isoformat()
    save()
