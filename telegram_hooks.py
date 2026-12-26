"""Route completed independent MACD Hooks to the configured Telegram destination."""
import math
from datetime import date, datetime, timedelta, timezone
from scanner_version import RELEASE, VERSION, HOOK_ID

UTC = timezone.utc

def current_bar(tf, raw, now):
    if tf == 'H4':
        stamp = datetime.fromisoformat(raw)
        if stamp.tzinfo is None:  # H4 scanner stores naive UTC labels.
            stamp = stamp.replace(tzinfo=UTC)
        stamp = stamp.astimezone(UTC)
        if timedelta(0) <= now - stamp <= timedelta(hours=6):
            return stamp.isoformat()
    else:
        bar = date.fromisoformat(raw)
        # 1W is labelled by Sunday. Only send after the week closes, never backfill
        # last week's opportunities from a midweek dashboard refresh.
        if (now.date() - bar).days == 1 and (tf == '1D' or (tf == '1W' and bar.weekday() == 6)
                                             or (tf == '1M' and now.day == 1)):
            return bar.isoformat()
    return None

def pending(data, route, sent, now, markets):
    if route not in ('1D','H4') or data.get('version') != VERSION or data.get('timeframe') != route:
        raise ValueError('Hook snapshot version/timeframe mismatch')
    now = now.astimezone(UTC)
    updated = datetime.fromisoformat(data['updated_at'])
    if updated.tzinfo is None or not timedelta(0) <= now-updated <= timedelta(hours=6 if route=='H4' else 24):
        raise ValueError('stale or invalid Hook snapshot')
    allowed = ('H4',) if route=='H4' else ('1D','1W')
    result = {tf: {} for tf in allowed}
    for row in data['opportunities']:
        tf, symbol, direction = row['Timeframe'], row['Ticker'], row['Direction']
        price = float(row['Close'])
        if (tf not in allowed or direction not in ('LONG','SHORT') or
            row['Market'] not in markets or not isinstance(symbol,str) or not symbol or
            len(symbol)>64 or not symbol.isprintable() or not math.isfinite(price) or price<=0):
            raise ValueError('invalid independent Hook row')
        bar = current_bar(tf,row['Date'],now)
        if not bar:
            continue
        key = '|'.join((HOOK_ID, symbol, tf, bar, direction))
        if key in sent:
            continue
        label = '🟢 LONG' if direction == 'LONG' else '🔴 SHORT'
        when = bar[:16].replace('T',' ')+' UTC' if tf=='H4' else bar
        period = 'Εβδομάδα έως' if tf=='1W' else 'Κερί'
        result[tf][key] = (f"{label} • {symbol} • {markets[row['Market']]}\n"
                           f"{period} {when} | Κλείσιμο {price:.7g}")
    return result

def notify(data, route, sent, now, markets, deliver, save):
    """Only acknowledge a batch after Telegram confirms acceptance."""
    groups = pending(data, route, sent, now, markets)
    for tf, entries in groups.items():
        header = (f'📌 MACD Hook • {tf} • v{RELEASE}\n'
                  'Προσέγγιση με επιβράδυνση και νέα απομάκρυνση χωρίς διασταύρωση.\n\n')
        footer = '\n\nΑνεξάρτητη ένδειξη χωρίς επιβεβαίωση Elliott. Δεν εκτελείται εντολή.'
        batch = []
        def flush():
            if not batch:
                return
            deliver(header + '\n\n'.join(entries[k] for k in batch) + footer)
            for k in batch:
                sent[k] = now.isoformat()
            save()
            batch.clear()
        size = len(header) + len(footer)
        for key in sorted(entries,key=lambda k:k.split('|')[-1]):
            if batch and batch[-1].split('|')[-1]!=key.split('|')[-1]:
                flush()
                size = len(header) + len(footer)
            n = len(entries[key])+2
            if size+n>3400:
                flush()
                size = len(header) + len(footer)
            batch.append(key)
            size += n
        flush()
        print('HOOK_TELEGRAM_SENT',tf,len(entries),flush=True)
