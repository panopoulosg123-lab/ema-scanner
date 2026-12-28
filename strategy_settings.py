"""One reviewed configuration for every scanner process. No mutable dashboard state."""

import json
from pathlib import Path
from wave3_daily import STAGES
from wave_degree import KEYS as DEGREES
from research.roblox_rule import LABELS as ROBLOX

MARKETS = ("US Stocks", "Greek Stocks", "US ETFs", "Commodities", "Crypto", "Forex")
EMA = {
    "warning": "warning",
    "confirmed": "confirmed",
    "WAVE 3 EXPANSION": "expansion",
}
HOOKS = (
    "approach_slow",
    "approach_any",
    "approach_no_slow",
    "brief_cross_slow",
    "brief_cross_any",
    "brief_cross_no_slow",
    "ordinary_cross",
)
WAVES = {
    f"wave_{span}_{name}"
    for span in (2, 3, 5, 8)
    for name in ("confirmed", "ema", "break3", "wave1")
}
EXTRAS = (
    set(ROBLOX)
    | {"roblox_rsi", "macd25_approach", "macd25_hook", "macd25_breakout"}
    | WAVES
    | set(STAGES)
    | set(DEGREES)
    | {"ema_" + key for key in EMA.values()}
    | {"hook_" + key for key in HOOKS}
)
CORE = {
    "confluence",
    "squeeze_cycle",
    "squeeze_1W",
    "squeeze_1M",
    "elliott_phases",

    "roblox_1W", "roblox_1M",
    "ema_original",
    "ema_legacy_h4",
    "structure_beta",
    "forex_tests",
    "hook_1D",
    "hook_1W",
    "hook_H4",
    "classic",
    "classic_telegram",
    "swing",
    "hidden",
    "fractal",
    "ema3",
    "synod",
    "accumulation_18",
    "accumulation_19",
    "squeeze_1D",
    "squeeze_H4",
    "structure",
    "bullish_continuation",
    "bearish_continuation",
    "divergence",
    "mtf",
    "mtf_beta",
    "combinations",
}
CHAMPIONS = {f"champion_{m}_{s}" for m in MARKETS for s in ("LONG", "SHORT")}


def validate(config):
    expected = CORE | CHAMPIONS | EXTRAS
    if set(config) != expected:
        raise ValueError(f"Strategy keys differ: {sorted(expected ^ set(config))}")
    for key, value in config.items():
        if key in EXTRAS:
            if value not in ("off", "dashboard", "telegram"):
                raise ValueError(key)
        elif type(value) is not bool:
            raise ValueError(key)
    return config


SETTINGS = validate(json.loads(Path(__file__).with_name("strategies.json").read_text()))


def enabled(key):
    return SETTINGS[key] not in (False, "off")


def champion(market, side):
    return enabled(f"champion_{market}_{side}")
