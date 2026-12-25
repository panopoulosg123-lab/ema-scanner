"""Restored displays. Never consult future outcomes, portfolio ranks or Telegram."""

import pandas as pd
from strategy_settings import enabled
from wave_structure_beta import scan_wave
from wave3_fx_alternative import indicators as fx_indicators
from backtest import indicators

BETA = (
    "ema21_sma200_cross",
    "macd_signal_cross",
    "macd_zero_cross",
    "hidden_continuation",
    "divergence_candidate",
    "hidden_rsi_divergence",
    "zone_candidate",
    "structure_confirmed",
)
FX = ("pullback", "breakout", "range")


def proximity(distance, limit=0.10, warning=0.15):
    return "MATCH" if distance <= limit else "NEAR" if distance <= warning else "OUT"


def profile(c, tf):
    c = c.dropna()
    if len(c) < 50:
        return None
    a = c.ewm(span=8, adjust=False).mean()
    b = c.ewm(span=21, adjust=False).mean()
    prev, delta = (a - b).iloc[-2:]
    cross = "LONG" if prev <= 0 < delta else "SHORT" if prev >= 0 > delta else "—"
    info = indicators(c) if tf != "1D · 1y" else None
    return dict(
        Timeframe=tf,
        Date=str(c.index[-1]),
        Distance=float(abs(delta / b.iloc[-1]) * 100),
        Cross=cross,
        Direction="LONG" if delta > 0 else "SHORT" if delta < 0 else "NEUTRAL",
        EMA8=float(a.iloc[-1]),
        EMA21=float(b.iloc[-1]),
        Alert=(info or {}).get("Alert"),
    )


def daily(f, end):
    end = pd.Timestamp(end)
    f = f.loc[f.index < end]
    if f.empty:
        return [], []
    profiles = []
    hits = []
    if enabled("ema_original"):
        c = f.Close.loc[f.index >= end - pd.DateOffset(years=3)]
        weekly = c.resample("W-FRI").last().dropna()
        for series, tf in [
            (c.loc[c.index >= end - pd.DateOffset(years=1)], "1D · 1y"),
            (c, "1D · 3y"),
            (weekly[weekly.index < end], "1W · FRI"),
        ]:
            row = profile(series, tf)
            if row:
                profiles.append(row)
    if len(f) < 200:
        return profiles, hits
    if enabled("structure_beta"):
        hits.extend(
            dict(Strategy=e["kind"], Direction=e["direction"])
            for e in scan_wave(f)
            if pd.Timestamp(e["date"]) == f.index[-1]
        )
    return profiles, hits


def scan_daily(f, t, m, end):
    f = f.loc[f.index < pd.Timestamp(end)]
    if f.empty or (pd.Timestamp(end) - f.index[-1]).days > 5:
        return [], []
    profiles, hits = daily(f, end)
    if m == "Forex" and enabled("forex_tests") and len(f) > 200:
        for (family, side), mask in fx_indicators(f)[1].items():
            if mask.iloc[-1]:
                hits.append(dict(Strategy="FX " + family, Direction=side))
    return (
        [dict(r, Ticker=t, Market=m) for r in profiles],
        [dict(r, Ticker=t, Market=m, Date=str(f.index[-1].date())) for r in hits],
    )


def utc_profile(raw, t, m, now):
    if not enabled("ema_legacy_h4"):
        return []
    c = raw.Close
    if isinstance(c, pd.DataFrame):
        c = c.iloc[:, 0]
    c = c.dropna().sort_index().tz_convert("UTC")
    c = c[~c.index.duplicated(keep="last")]
    c = c[
        (c.index >= now - pd.Timedelta(days=60))
        & (c.index + pd.Timedelta(hours=1) <= now)
        & (c > 0)
    ]
    groups = c.resample("4h", label="right", closed="left")
    series = groups.last()[groups.count() == 4]
    r = profile(series[series.index <= now], "H4 · UTC")
    return [dict(r, Ticker=t, Market=m)] if r else []
