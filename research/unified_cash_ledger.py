"""One EUR cash pool per horizon. Daily adjusted Open/Close in EUR."""

from collections import defaultdict
from dataclasses import dataclass

import numpy as np
import pandas as pd

from research.unified_backtest_metrics import END, HORIZONS, START


@dataclass
class Position:
    asset: str
    strategy: str
    side: int
    entry_time: pd.Timestamp
    entry: float
    stake: float
    due: pd.Timestamp

    def value(self, price):
        return self.stake * (1 + self.side * (price / self.entry - 1))


def simulate(
    signals,
    prices,
    horizon,
    initial=10000.0,
    fraction=0.05,
    fee=0.002,
    *,
    single=False,
    exits=None,
):
    """Confirmed daily signals enter next session. Reserve full short collateral.
    Fees charged on exit. Liquidate remaining positions at sample end.
    """
    if horizon not in HORIZONS or not (
        initial > 0 and 0 < fraction <= 0.05 and 0 <= fee < 1
    ):
        raise ValueError("Invalid portfolio parameters")
    # Optional paper fills keyed by (asset, entry session, side).
    # Read a fill only at that session's close, never for ranking orders.
    exits = exits or {}
    calendar = set()
    quotes = {}
    for asset, bars in prices.items():
        idx = bars.index
        if (
            not isinstance(idx, pd.DatetimeIndex)
            or idx.tz is not None
            or not idx.equals(idx.normalize())
            or not idx.is_unique
            or not idx.is_monotonic_increasing
            or idx.hasnans
        ):
            raise ValueError(f"Bad sessions: {asset}")
        bars = bars.loc[(idx >= START) & (idx < END), ["Open", "Close"]]
        a = bars.to_numpy(float)
        if bars.empty or not np.isfinite(a).all() or (a <= 0).any():
            raise ValueError(f"Invalid EUR prices: {asset}")
        quotes[asset] = bars
        calendar.update(bars.index)
    if not calendar:
        raise ValueError("Empty universe")
    days = sorted(calendar)
    orders = defaultdict(list)
    keys = ["asset", "strategy", "direction", "confirmed_at"]
    signals = signals[keys].copy()
    signals["confirmed_at"] = pd.to_datetime(signals.confirmed_at, errors="raise")
    if signals.isna().any().any() or not signals.direction.isin([-1, 1]).all():
        raise ValueError("Invalid signals")
    unfilled = 0
    for asset, strategy, side, t in signals.drop_duplicates().itertuples(
        index=False, name=None
    ):
        if not pd.Timestamp(START) <= t < pd.Timestamp(END):
            continue
        dates = quotes[asset].index
        i = dates.get_loc(t)
        if i + 1 == len(dates):
            unfilled += 1
            continue
        due = dates[i + horizon] if i + horizon < len(dates) else None
        if strategy == "Champions":
            due = None
        orders[dates[i + 1]].append((asset, strategy, side, due))

    cash = peak = initial
    active = []
    history = []
    trades = []
    rejected = 0

    def mark(asset, day, column):
        frame = quotes[asset]
        if day in frame.index:
            return float(frame.at[day, column])
        # Market closed: carry the previous close, never a future quote.
        return float(frame.Close.iloc[frame.index.searchsorted(day) - 1])

    for day in days:
        batch = orders[day]
        if single and batch:
            busy = {p.asset for p in active}
            grouped = defaultdict(list)
            for order in batch:
                grouped[order[0]].append(order)
            accepted = []
            for asset, group in grouped.items():
                if asset in busy or len({o[2] for o in group}) > 1:
                    continue
                chosen = next((o for o in group if o[1] == "Champions"), group[0])
                accepted.append(
                    (
                        asset,
                        " + ".join(sorted({o[1] for o in group})),
                        chosen[2],
                        chosen[3],
                    )
                )
            rejected += len(batch) - len(accepted)
            batch = accepted
        if batch:
            equity = cash + sum(p.value(mark(p.asset, day, "Open")) for p in active)
            stake = min(equity * fraction, cash / len(batch))
            if stake < 1e-8:
                rejected += len(batch)
            else:
                cash = max(0.0, cash - stake * len(batch))
                for asset, strategy, side, due in batch:
                    active.append(
                        Position(
                            asset,
                            strategy,
                            side,
                            day,
                            mark(asset, day, "Open"),
                            stake,
                            due,
                        )
                    )
        remaining = []
        held = 0.0
        for p in active:
            price = mark(p.asset, day, "Close")
            fill = exits.get((p.asset, p.entry_time, p.side))
            triggered = fill is not None and day == fill[0]
            if triggered:
                price = fill[1]
            value = p.value(price)
            if triggered or day == p.due or day == days[-1] or value <= 0:
                proceeds = value - fee * p.stake
                cash += proceeds
                reason = (
                    "margin" if value <= 0 else "horizon" if day == p.due else "end"
                )
                if triggered:
                    reason = fill[2]
                trades.append(
                    dict(
                        vars(p),
                        exit_time=day,
                        exit=price,
                        pnl=proceeds - p.stake,
                        reason=reason,
                    )
                )
            else:
                remaining.append(p)
                held += value
        # A gap can exceed short collateral. Sell the largest liquid holding
        # first at this close, charging fees and retaining the entire gap loss.
        while cash < -1e-8:
            liquid = [q for q in remaining if day in quotes[q.asset].index]
            if not liquid:
                break

            def proceeds_for(q, day=day):
                return q.value(mark(q.asset, day, "Close")) - fee * q.stake

            q = max(liquid, key=proceeds_for)
            proceeds = proceeds_for(q)
            if proceeds <= 0:
                break
            price = mark(q.asset, day, "Close")
            held -= q.value(price)
            cash += proceeds
            remaining.remove(q)
            trades.append(
                dict(
                    vars(q),
                    exit_time=day,
                    exit=price,
                    pnl=proceeds - q.stake,
                    reason="forced",
                )
            )
        active = remaining
        equity = cash + held
        if cash < -1e-8 or equity <= 0:
            raise ValueError(f"Margin deficit on {day}")
        peak = max(peak, equity)
        history.append(
            {
                "date": day,
                "cash": cash,
                "equity": equity,
                "positions": len(active),
                "drawdown_pct": 100 * (equity / peak - 1),
            }
        )
    curve = pd.DataFrame(history)
    pnl = np.array([p["pnl"] for p in trades])
    if not np.isclose(initial + pnl.sum(), cash):
        raise ArithmeticError("Ledger mismatch")
    summary = {
        "horizon": horizon,
        "initial": initial,
        "final": cash,
        "return_pct": 100 * (cash / initial - 1),
        "trades": len(trades),
        "rejected": rejected,
        "unfilled": unfilled,
        "win_pct": float(100 * (pnl > 0).mean()) if len(trades) else None,
        "max_drawdown_pct": float(-curve.drawdown_pct.min()),
    }
    return summary, curve, pd.DataFrame(trades)
