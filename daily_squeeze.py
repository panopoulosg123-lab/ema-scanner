"""Daily and H4 Squeeze ON only. BB SMA20 +/- 2 population SD, KC EMA20 +/- 1.5 Wilder ATR20."""
import numpy as np
import pandas as pd
from telegram_hooks import current_bar
from scanner_version import VERSION


def entered(bb_low, bb_high, kc_low, kc_high):
    bounds = np.array([bb_low, bb_high, kc_low, kc_high], dtype=float)
    if not np.isfinite(bounds).all():
        return False
    inside = (bounds[0] > bounds[2]) & (bounds[1] < bounds[3])
    return bool(inside[-1] and not inside[-2])


def scan_squeeze(frame, ticker, market, end):
    f = frame.loc[frame.index < pd.Timestamp(end, tz=frame.index.tz)]
    if len(f) < 21 or (pd.Timestamp(end).date() - f.index[-1].date()).days != 1:
        return None
    return _scan(f, ticker, market, str(f.index[-1].date()))


def scan_squeeze_h4(frame, ticker, market, now):
    # The existing H4 aggregator labels completed bars by UTC close.
    clock = pd.to_datetime(now, utc=True)
    f = frame.loc[pd.to_datetime(frame.index, utc=True) <= clock]
    if len(f) < 21:
        return None
    stamp = pd.to_datetime(f.index[-1], utc=True)
    if clock - stamp > pd.Timedelta(hours=6):
        return None
    return _scan(f, ticker, market, stamp.isoformat())


def _scan(f, ticker, market, label):
    if not np.isfinite(f[['High','Low','Close']].to_numpy(dtype=float)).all():
        return None
    close = f.Close
    mid = close.rolling(20).mean()
    width = 2 * close.rolling(20).std(ddof=0)
    center = close.ewm(span=20, adjust=False).mean()
    prev = close.shift()
    tr = pd.concat([f.High-f.Low, (f.High-prev).abs(), (f.Low-prev).abs()], axis=1).max(axis=1)
    seeded = tr.iloc[19:].copy()
    seeded.iloc[0] = tr.iloc[:20].mean()
    radius = 1.5 * seeded.ewm(alpha=1/20, adjust=False).mean()
    if entered(*[s.tail(2) for s in (mid-width, mid+width, center-radius, center+radius)]):
        return dict(ticker=ticker, market=market, date=label)


def notify_squeeze(data, sent, now, markets, deliver, save):
    tf = data['timeframe']
    if data['version'] != VERSION or tf not in ('1D','H4'):
        raise ValueError('incompatible squeeze snapshot')
    title = 'Ημερήσιο' if tf == '1D' else 'H4 • Τετράωρο'
    header = (f'🟠 Squeeze ON • {title}\n'
              'Και οι δύο Bollinger μπήκαν στο Keltner. Συμπίεση χωρίς ένδειξη κατεύθυνσης.\n')
    batch = {}

    def flush():
        if batch:
            deliver(header + '\n'.join(batch.values()))
            sent.update(dict.fromkeys(batch, now.isoformat()))
            save()
            batch.clear()

    for row in sorted(data.get('squeeze_on', []), key=lambda r: (r['market'], r['ticker'])):
        stamp = current_bar(tf, row['date'], now)
        if not stamp:
            continue
        key = f"squeeze-on|{tf}|{row['ticker']}|{stamp}"
        if key in sent or key in batch:
            continue
        when = stamp if tf == '1D' else stamp[:16].replace('T', ' ') + ' UTC'
        line = f"{row['ticker']} • {markets[row['market']]} • {when}"
        if len(('\n'.join(batch.values()) + line).encode('utf-16-le')) > 6800:
            flush()
        batch[key] = line
    flush()
