"""Independent daily EMA clusters. Price position is informational only."""
from math import isfinite
from telegram_hooks import current_bar
from scanner_version import VERSION

PERIODS = (8, 21, 50, 200)


MAX_GAP_PERCENT = 1.0


def candidate(prev, values, n):
    old, new = prev[:n], values[:n]
    if len(old) != n or len(new) != n or not all(isfinite(x) and x > 0 for x in (*old, *new)):
        return None
    # Preserve strict ordering of every participating pair on completed bars.
    for i in range(n):
        for j in range(i):
            if (old[i] - old[j]) * (new[i] - new[j]) <= 0:
                return None
    # Both EMA slopes must agree. SMA50 is a reference, not a directional filter.
    if (new[0] - old[0]) * (new[1] - old[1]) <= 0:
        return None
    if any(abs(new[i] - new[-1]) >= abs(old[i] - old[-1]) for i in range(n-1)):
        return None
    gap = 200 * (max(new) - min(new)) / (max(new) + min(new))
    if gap <= MAX_GAP_PERCENT:
        return dict(size=n, gap=gap, bias="LONG" if new[0] > old[0] else "SHORT")


def detect(history):
    if len(history) < 2:
        return []
    prev, values = history[-2][0], history[-1][0]
    results = []
    for n in (2, 3):
        event = candidate(prev, values, n)
        if event and (len(history) == 2 or not candidate(history[-3][0], prev, n)):
            results.append(event)
    return results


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
    daily = averages(frame).tail(6)
    history = [(tuple(float(row[f'e{k}']) for k in PERIODS), float(price))
               for (_, row), price in zip(daily.iterrows(), frame.Close.tail(6))]
    values, close = history[-1]
    motion = pair_motion(history[-2][0], values)
    position = price_position(close, values)
    return [dict(event, ticker=ticker, market=market, date=str(frame.index[-1].date()),
                 motion=motion, position=position, close=close)
            for event in detect(history)]


def notify_synods(data, sent, now, markets, deliver, save):
    if data['version'] != VERSION or data['timeframe'] != '1D':
        raise ValueError('incompatible daily snapshot')
    events = data.get('ema_synods', [])
    for n in (3, 2):
        names = "EMA8/21 + SMA50" if n == 3 else "EMA8/21"
        header = f'🔔 Σύνοδος {names} • Ημερήσιο\n'
        batch = {}

        def flush():
            if batch:
                deliver(header + '\n'.join(batch.values()))
                sent.update(dict.fromkeys(batch, now.isoformat()))
                save()
                batch.clear()

        previous = None
        for r in sorted(events, key=lambda x: (x['bias'], x['market'], x['ticker'])):
            if r['size'] != n or not current_bar('1D', r['date'], now):
                continue
            key = f"synod-{n}|{r['ticker']}|{r['date']}"
            if key in sent or key in batch:
                continue
            if previous != r['bias']:
                flush()
            previous = r['bias']
            line = (f"{r['ticker']} • {markets[r['market']]} • {r['date']} • "
                    f"{r['gap']:.3f}% • κλίση EMA8/21 {r['bias']}")
            if "motion" in r:
                line += (f"\n8/21: {r['motion']} • Κλείσιμο {r['close']:.7g} "
                         f"{r['position']}")
            if len(('\n'.join(batch.values()) + line).encode('utf-16-le')) > 6800:
                flush()
            batch[key] = line
        flush()
