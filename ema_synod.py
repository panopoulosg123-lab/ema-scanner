"""Independent daily EMA clusters. Price position is informational only."""
from math import isfinite
from telegram_hooks import current_bar
from scanner_version import VERSION

PERIODS = (8, 21, 50, 200)


MAX_GAP_PERCENT = 1.0


def candidate(prev, values):
    n = 3
    old, new = prev[:n], values[:n]
    if len(old) != n or len(new) != n or not all(isfinite(x) and x > 0 for x in (*old, *new)):
        return None
    # Preserve strict ordering of every participating pair on completed bars.
    for i in range(n):
        for j in range(i):
            if (old[i] - old[j]) * (new[i] - new[j]) <= 0:
                return None
    # The SMA sets the direction. Both EMAs approach from the opposite side.
    direction = new[2] - old[2]
    if direction == 0 or abs(new[0]-new[1]) >= abs(old[0]-old[1]):
        return None
    for i in (0,1):
        if direction * (new[i]-new[2]) <= 0 or direction * (new[i]-old[i]) >= 0:
            return None
    gap = 200 * (max(new) - min(new)) / (max(new) + min(new))
    if gap <= MAX_GAP_PERCENT:
        return dict(size=n, gap=gap, bias="LONG" if direction > 0 else "SHORT")


def tangled(history):
    if len(history) < 11:
        return None
    rows = [values[:3] for values, _ in history[-11:]]
    if not all(isfinite(x) and x > 0 for row in rows for x in row):
        return None
    high, low = max(rows[-1]), min(rows[-1])
    gap = 200 * (high - low) / (high + low)
    if gap > MAX_GAP_PERCENT:
        return None
    slopes = [sum(100 * (b[i]-a[i])/a[i] for a,b in zip(rows,rows[1:])) / 10
              for i in range(3)]
    if max(map(abs, slopes)) > 0.10 + 1e-12:
        return None
    # Ties retain the last strict ordering within the five-close window.
    signs, participants, changes = {}, set(), 0
    for row in rows[-5:]:
        changed = False
        for i,j in ((0,1),(0,2),(1,2)):
            delta = row[i]-row[j]
            if delta == 0:
                continue
            if signs.get((i,j),0)*delta < 0:
                changed = True
                participants.update((i,j))
            signs[i,j] = delta
        changes += changed
    if changes >= 2 and len(participants)==3:
        return dict(size=3, variant="tangled", bias="NEUTRAL", gap=gap,
                    flips=changes, slopes=slopes)


def detect(history):
    if len(history)<2:
        return []
    results = []
    event = candidate(history[-2][0],history[-1][0])
    if event and (len(history)==2 or not candidate(history[-3][0],history[-2][0])):
        results.append(event)
    neutral = tangled(history)
    if neutral and not tangled(history[:-1]):
        results.append(neutral)
    return results


def replay(frame):
    """Causal daily setup events for backtests, with no position assumptions."""
    from wave3_research import averages
    daily = averages(frame)
    history = []
    for date, row in daily.iterrows():
        history.append((tuple(row[f'e{k}'] for k in PERIODS), frame.at[date,'Close']))
        history = history[-12:]
        for event in detect(history):
            yield dict(event, date=str(date.date()))


def pair_motion(previous, current):
    """Signed EMA8 minus EMA21, independent of price normalization and SMA50."""
    if not all(isfinite(x) for x in (*previous[:2], *current[:2])):
        return "—"
    old = previous[0] - previous[1]
    new = current[0] - current[1]
    if new == 0:
        return "Ταύτιση"
    if old <= 0 < new:
        return "Ανοδική διασταύρωση"
    if old >= 0 > new:
        return "Καθοδική διασταύρωση"
    if abs(new) < abs(old):
        return "Ανοδική σύγκλιση" if new < 0 else "Καθοδική σύγκλιση"
    return "Απομάκρυνση" if abs(new) > abs(old) else "Σταθερή απόσταση"


def price_position(close, values):
    groups = {"πάνω από": [], "κάτω από": [], "ίσο με": []}
    for period, value in zip(PERIODS, values):
        if isfinite(value):
            relation = "πάνω από" if close > value else "κάτω από" if close < value else "ίσο με"
            groups[relation].append(period)
    parts = []
    for label, nums in groups.items():
        labels = []
        for prefix, periods in (("EMA", (8,21)), ("SMA", (50,200))):
            group = [str(n) for n in nums if n in periods]
            if group:
                labels.append(prefix + "/".join(group))
        if labels:
            parts.append(label + " " + " και ".join(labels))
    return " · ".join(parts)


def scan_daily(frame, ticker, market, end):
    from wave3_research import averages
    if len(frame) < 22 or str(frame.index[-1].date()) >= end:
        return []
    daily = averages(frame).tail(12)
    history = [(tuple(float(row[f'e{k}']) for k in PERIODS), float(price))
               for (_, row), price in zip(daily.iterrows(), frame.Close.tail(12))]
    values, close = history[-1]
    motion = pair_motion(history[-2][0], values)
    position = price_position(close, values)
    return [dict(event, ticker=ticker, market=market, date=str(frame.index[-1].date()),
                 motion=motion, position=position, close=close)
            for event in detect(history)]


def notify_synods(data, sent, now, markets, deliver, save):
    if data['version'] != VERSION or data['timeframe'] != '1D':
        raise ValueError('incompatible daily snapshot')
    from telegram_groups import deliver_groups
    entries = []
    for r in data.get("ema_synods", []):
        if r["size"] != 3 or not current_bar("1D", r["date"], now):
            continue
        neutral = r.get("variant") == "tangled"
        prefix = "synod-tangled" if neutral else "synod-3"
        key = f"{prefix}|{r['ticker']}|{r['date']}"
        name = "Πλέξη" if neutral else "Σύνοδος"
        title = f"{name} EMA8/21 + SMA50 • 1D • {r['bias']}"
        line = f"{r['ticker']} • {markets[r['market']]} • {r['date']} • εύρος {r['gap']:.3f}%"
        if neutral:
            slopes = " / ".join(f"{x:+.3f}%" for x in r["slopes"])
            line += f"\nΑλλαγές σειράς {r['flips']}/4 • κλίσεις 10 ημερών 8/21/50 {slopes}"
        else:
            line += "\nEMA8/21 ↓ προς SMA50 ↑" if r["bias"]=="LONG" else "\nEMA8/21 ↑ προς SMA50 ↓"
        if "motion" in r:
            line += f"\n8/21: {r['motion']} • Κλείσιμο {r['close']:.7g} {r['position']}"
        entries.append((title,key,line))
    deliver_groups(entries,sent,now,deliver,save)
