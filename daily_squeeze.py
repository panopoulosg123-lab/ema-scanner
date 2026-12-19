"""Daily Squeeze ON only. BB SMA20 +/- 2 population SD, KC EMA20 +/- 1.5 Wilder ATR20."""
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
        return dict(ticker=ticker, market=market, date=str(f.index[-1].date()))


def notify_squeeze(data, sent, now, markets, deliver, save):
    if data['version'] != VERSION or data['timeframe'] != '1D':
        raise ValueError('incompatible daily snapshot')
    header = ('🟠 Squeeze ON • Ημερήσιο\n'
              'Και οι δύο Bollinger μπήκαν στο Keltner. Συμπίεση χωρίς ένδειξη κατεύθυνσης.\n')
    batch = {}

    def flush():
        if batch:
            deliver(header + '\n'.join(batch.values()))
            sent.update(dict.fromkeys(batch, now.isoformat()))
            save()
            batch.clear()

    for row in sorted(data.get('squeeze_on', []), key=lambda r: (r['market'], r['ticker'])):
        if not current_bar('1D', row['date'], now):
            continue
        key = f"squeeze-on|1D|{row['ticker']}|{row['date']}"
        if key in sent or key in batch:
            continue
        line = f"{row['ticker']} • {markets[row['market']]} • {row['date']}"
        if len(('\n'.join(batch.values()) + line).encode('utf-16-le')) > 6800:
            flush()
        batch[key] = line
    flush()
