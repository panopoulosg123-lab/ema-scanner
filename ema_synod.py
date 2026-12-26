"""Independent daily EMA clusters. Range is measured against the closing price."""
from math import isfinite
from itertools import combinations
from telegram_hooks import current_bar
from scanner_version import VERSION

PERIODS = (8, 21, 50, 200)


def spread(values, close):
    if not isfinite(close) or close <= 0 or not all(isfinite(x) and x > 0 for x in values):
        return None
    return 100 * (max(values) - min(values)) / close


def mixed(window):
    """Two or more reversal sessions in five closes, involving all three EMAs."""
    signs = {}
    involved = set()
    count = 0
    for values, close in window:
        if spread(values[:3], close) is None:
            signs.clear()
            involved.clear()
            count = 0
            continue
        changed = False
        for i, j in combinations(range(3), 2):
            diff = values[i] - values[j]
            if diff:
                sign = diff > 0
                if signs.get((i, j), sign) != sign:
                    changed = True
                    involved.update((i, j))
                signs[i, j] = sign
        count += int(changed)
    return count if count >= 2 and len(involved) == 3 else 0


def detect(history):
    if len(history) < 2:
        return []
    values, close = history[-1]
    prev, old_close = history[-2]
    a, b, c, _ = values
    bias = 'LONG' if a > b > c else 'SHORT' if a < b < c else 'Μικτή'
    results = []
    for n in (2, 3, 4):
        gap = spread(values[:n], close)
        before = spread(prev[:n], old_close)
        if gap is None or gap > 1 or before is None:
            continue
        if before > 1:
            results.append(dict(size=n, gap=gap, flips=0, bias=bias))
    flips = mixed(history[-5:])
    if flips and not mixed(history[:-1][-5:]):
        results.append(dict(size=0, gap=spread(values[:3], close), flips=flips, bias=bias))
    return results


def pair_motion(previous, current):
    """Signed EMA8 minus EMA21, independent of price normalization and EMA50."""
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
            groups[relation].append(str(period))
    return " · ".join(label + " EMA" + "/".join(nums)
                      for label, nums in groups.items() if nums)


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
    for n in (0, 4, 3, 2):
        names = '/'.join(map(str, PERIODS[:n]))
        header = f'🔔 Σύνοδος {n} EMA • {names} • Ημερήσιο\n'
        if n == 0:
            header = '🔀 Μικτή • Εναλλαγές EMA 8/21/50 • Ημερήσιο\n'
        batch = {}

        def flush():
            if batch:
                deliver(header + '\n'.join(batch.values()))
                sent.update(dict.fromkeys(batch, now.isoformat()))
                save()
                batch.clear()

        for r in sorted(events, key=lambda x: (x['market'], x['ticker'])):
            if r['size'] != n or not current_bar('1D', r['date'], now):
                continue
            key = f"synod-{n}|{r['ticker']}|{r['date']}"
            if key in sent or key in batch:
                continue
            line = (f"{r['ticker']} • {markets[r['market']]} • {r['date']} • "
                    f"{r['gap']:.3f}% • σειρά 8/21/50 {r['bias']}")
            if r['flips'] >= 2:
                line += f" • αλλαγές σειράς σε {r['flips']} από 5 κλεισίματα"
            if "motion" in r:
                line += (f"\n8/21: {r['motion']} • Κλείσιμο {r['close']:.7g} "
                         f"{r['position']}")
            if len(('\n'.join(batch.values()) + line).encode('utf-16-le')) > 6800:
                flush()
            batch[key] = line
        flush()
