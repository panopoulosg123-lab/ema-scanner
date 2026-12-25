"""Research accounts. Keep the official paper exits and independent signal families."""

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from research.champion_replay import OUT, ROOT, bars
from research.unified_cash_ledger import simulate
from research.unified_run import HORIZONS, KEYS, START, universe

SPLIT = "2025-12-24"


def paper_fill(f, row, side, fx):
    start = pd.Timestamp(row["entry_date"])
    entry = f.at[start, "Open"]
    if not np.isclose(entry, row["entry_price"]):
        raise ValueError("Entry mismatch")
    stop, target = row["stop"], row["target"]
    path = f.loc[start:].iloc[: int(row["plan"].split("_")[1])]
    for k, b in enumerate(path.itertuples(), 1):
        if b.Low <= stop if side == 1 else b.High >= stop:
            px = min(b.Open, stop) if side == 1 else max(b.Open, stop)
            reason = "stop"
        elif b.High >= target if side == 1 else b.Low <= target:
            px, reason = target, "target"
        elif k == int(row["plan"].split("_")[1]):
            px, reason = b.Close, "timeout"
        else:
            continue
        if (
            row["status"] != "closed"
            or b.Index != pd.Timestamp(row["exit_date"])
            or not np.isclose(100 * (side * (px / entry - 1) - 0.003), row["net_pct"])
        ):
            raise ValueError(f"Paper exit mismatch {row}")
        return b.Index, px / fx.at[b.Index], reason
    if row["status"] != "open":
        raise ValueError("Unexplained open trade")


def accounts(items, out, pilot):
    quotes, exits, coverage, events, audit = {}, {}, [], [], []
    rates = {}
    for item in items:
        t, m = item["ticker"], item["market"]
        info = {"asset": t, "market": m, "status": "missing"}
        coverage.append(info)
        file = OUT / f"{t}.json"
        if not file.exists() and not (
            pilot and (ROOT / f"{t}.csv").exists() and len(bars(t)) < 201
        ):
            if (ROOT / f"{t}.csv").exists():
                f = bars(t)
                info.update(
                    status="history excluded",
                    first=f.index.min(),
                    last=f.index.max(),
                    sessions=len(f.loc[START:]),
                )
            continue
        rows = json.loads(file.read_text()) if file.exists() else []
        audit.extend(rows)
        f = bars(t).loc[START:]
        info.update(
            status="ok" if file.exists() else "short for Champions",
            first=f.index[0],
            last=f.index[-1],
            sessions=len(f),
        )
        if not pilot and not rows:
            continue
        currency = "EUR" if m == "Greek Stocks" else t[3:6] if m == "Forex" else "USD"
        fx = pd.Series(1.0, index=f.index)
        if currency != "EUR":
            if currency not in rates:
                rates[currency] = bars("EUR" + currency + "=X").Close
            fx[:] = (
                rates[currency]
                .reindex(
                    f.index - pd.Timedelta(days=1),
                    method="ffill",
                    tolerance=pd.Timedelta(days=6),
                )
                .values
            )
        if fx.isna().any():
            raise ValueError(f"FX missing {t}")
        quotes[t] = f[["Open", "Close"]].div(fx, axis=0)
        for row in rows:
            if row["status"] not in ("closed", "open"):
                continue
            side = 1 if row["direction"] == "LONG" else -1
            date = pd.Timestamp(row["signal_date"])
            entry = pd.Timestamp(row["entry_date"])
            if f.index[f.index.get_loc(date) + 1] != entry:
                raise ValueError("Not next open")
            events.append([t, "Champions", side, date])
            exits[t, entry, side] = paper_fill(f, row, side, fx)
    pd.DataFrame(coverage).to_csv(out / "coverage.csv", index=False)
    pd.DataFrame(audit).to_csv(out / "paper.csv", index=False)
    return quotes, exits, pd.DataFrame(events, columns=KEYS)


def evaluate(out, quotes, exits, groups):
    reports = []

    def test(name, signals, h, period, side):
        sample = signals
        if side:
            sample = sample[sample.direction == side]
        if period == "last_year":
            sample = sample[sample.confirmed_at >= SPLIT]
        if sample.empty:
            return
        prices = {t: quotes[t] for t in sample.asset.unique()}
        if period == "last_year":
            prices = {t: f.loc[SPLIT:] for t, f in prices.items()}
        fills = exits if (sample.strategy == "Champions").any() else {}
        summary, c, tr = simulate(
            sample, prices, h, single=True, fee=0.003, exits=fills
        )
        if tr.empty:
            return
        gain = tr.pnl.clip(lower=0).sum()
        loss = -tr.pnl.clip(upper=0).sum()
        reports.append(
            dict(
                account=name,
                period=period,
                side={0: "both", 1: "LONG", -1: "SHORT"}[side],
                profit_factor=gain / loss if loss else None,
                cost=tr.stake.sum() * 0.003,
                assets=tr.asset.nunique(),
                **summary,
            )
        )
        if not side and period == "all" or name == "Champions":
            suffix = "" if not side and period == "all" else f"-{period}-{side}"
            tr.to_csv(out / f"{name}-{h}{suffix}-trades.csv", index=False)
            c.to_csv(out / f"{name}-{h}{suffix}-equity.csv", index=False)

    for name, sample in groups.items():
        for h in [60] if name.startswith("Champions") else HORIZONS:
            for side in (0, 1, -1):
                test(name, sample, h, "all", side)
            test(name, sample, h, "last_year", 0)
    report = pd.DataFrame(reports)
    report.loc[report.account.str.startswith("Champions"), "horizon"] = 0
    report.to_csv(out / "accounts.csv", index=False)


def main(out, full=False, extra=None):
    out.mkdir(exist_ok=False, parents=True)
    items = universe(full)
    quotes, exits, events = accounts(items, out, not full)
    groups = {"Champions": events}
    for market in sorted({i["market"] for i in items}):
        names = [i["ticker"] for i in items if i["market"] == market]
        groups["Champions " + market] = events[events.asset.isin(names)]
    if extra:
        other = pd.read_csv(extra, parse_dates=["confirmed_at"])
        events = pd.concat([events, other], ignore_index=True).drop_duplicates()
        groups.update(dict(tuple(other.groupby("strategy"))))
        daily = events[~events.strategy.str.startswith(("H4", "MTF"))]
        groups["Combined"] = daily
        recent = events[events.confirmed_at >= pd.Timestamp("2025-01-03")]
        groups["Combined recent incl H4"] = recent
        # Treat Champions and generic Elliott as one vote.
        daily = daily.copy()
        daily["vote"] = daily.strategy.replace({"Champions": "Elliott"})
        counts = daily.groupby(["asset", "confirmed_at", "direction"]).vote.transform(
            "nunique"
        )
        conflicts = daily.groupby(["asset", "confirmed_at"]).direction.transform(
            "nunique"
        )
        groups["Confluence"] = daily[(counts >= 2) & (conflicts == 1)]
    events.to_csv(out / "signals.csv", index=False)
    evaluate(out, quotes, exits, groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--extra", type=Path)
    main(**vars(parser.parse_args()))
