"""Presentation and independent scanner snapshots. No trading or delivery filters."""

from pathlib import Path
import json
from strategy_settings import SETTINGS, CHAMPIONS, EXTRAS, enabled

FEEDS = {
    "structure": ("structure", "bullish_continuation", "bearish_continuation"),
    "divergence": ("divergence",),
    "mtf": ("mtf", "mtf_beta"),
}


def publish(feed, now, checked, total, rows):
    if not checked:
        return
    path = Path("data") / f"latest_{feed}.json"
    path.parent.mkdir(exist_ok=True)
    data = dict(updated_at=now.isoformat(), checked=checked, total=total, rows=rows)
    path.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False))


def observation(item, key, event, stage, tf="1D"):
    return dict(
        Strategy=key,
        Ticker=item["ticker"],
        Market=item["market"],
        Timeframe=tf,
        Direction=event["direction"],
        Date=str(event["date"]),
        Stage=stage,
        Price=float(event.get("level", event.get("price"))),
    )


def frames(key):
    if key in ("confluence","squeeze_cycle","elliott_phases"):
        return "H4 / 1D / 1W / 1M"
    if key in ("squeeze_1W","squeeze_1M"):
        return key[-2:]
    if key in ("roblox_1W", "roblox_1M"):
        return key[-2:]
    if key in ("roblox", "roblox_rsi") or key.startswith("roblox26_"):
        return "1D / 1W / 1M"
    if key.startswith("macd25_"):
        return "1D / 1W / 1M / H4"
    if key == "ema_original":
        return "1D / 1W"
    if key == "ema_legacy_h4":
        return "H4 UTC"
    if key in CHAMPIONS or key == "combinations":
        return "1D / H4"
    if key in ("mtf", "mtf_beta"):
        return "1M / 1W / 1D / H2 / 30m"
    if key in ("hidden", "swing", "fractal", "ema3", "squeeze_H4", "hook_H4"):
        return "H4"
    if key == "hook_1W":
        return "1W"
    if key in EXTRAS and key.startswith("hook_"):
        return "1D / 1W / H4"
    if key.startswith("ema_"):
        return "1D / 1W"
    return "1D"


def catalog():
    for k in sorted(SETTINGS):
        if k == "classic_telegram":
            continue
        yield {
            "Στρατηγική": k,
            "Πλαίσιο": frames(k),
            "Ανίχνευση": "Ενεργή" if enabled(k) else "Ανενεργή",
        }


def visible(rows, cats, side, search, names):
    return [
        r
        for r in rows
        if r["Market"] in cats
        and side in ("ALL", r["Direction"])
        and search.casefold()
        in (r["Ticker"] + " " + names.get(r["Ticker"], "")).casefold()
    ]


def setups(data):
    for field, name in [("squeeze_on", "Squeeze"), ("ema_synods", "EMA Synod")]:
        for r in data.get(field, []):
            yield dict(
                Strategy="EMA Synod Tangled" if r.get("variant")=="tangled" else name,
                Ticker=r["ticker"],
                Market=r["market"],
                Date=r["date"],
                Direction=r.get("bias", "—"),
                Bias=r.get("bias", "—"),
                **({"EMA8/21": r["motion"], "Κλείσιμο": r["close"],
                    "Θέση κλεισίματος": r["position"]} if "motion" in r else {}),
                **({"Κλίσεις 10ημ 8/21/50": " / ".join(f"{x:+.3f}%" for x in r["slopes"])} if "slopes" in r else {}),
                Size=r.get("size"),
                Gap=r.get("gap"),
                Flips=r.get("flips"),
            )
    yield from data.get("setup_breakouts", [])
