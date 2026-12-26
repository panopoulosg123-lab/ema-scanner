"""Daily 2.4. Closed OHLC bars in chronological order. No future pivots."""
import numpy as np

STAGES = ("wave3_early", "wave3_breakout", "wave3_confirmed")


def events(frame):
    if not frame.index.is_monotonic_increasing or not frame.index.is_unique:
        raise ValueError("Expected unique chronological bars")
    close = frame.Close
    ema = lambda n: close.ewm(span=n, adjust=False).mean()
    macd = ema(12) - ema(26)
    hist = macd - macd.ewm(span=9, adjust=False).mean()
    fast, slow, sma = ema(8), ema(21), close.rolling(50).mean()
    for side in (1, -1):
        # Reflect shorts so the same comparisons and state machine apply.
        top, bottom = (frame.High, frame.Low) if side == 1 else (-frame.Low, -frame.High)
        resistance = top.shift().rolling(10).max().to_numpy()
        peak = top.rolling(200).max().to_numpy()
        a, b, s, price, line, momentum = (
            side * x.to_numpy(dtype=float) for x in (fast, slow, sma, close, macd, hist)
        )
        spread = (a - s) / np.abs(price)
        expanded = (a > b) & (b > s) & (spread >= .03)
        high, low = top.to_numpy(), bottom.to_numpy()
        valid = np.isfinite(frame[['High', 'Low', 'Close']]).all(axis=1) & (frame.Low > 0)
        ready = valid.rolling(200).sum().to_numpy() == 200
        anchor = None
        stage = 0
        for i in range(199, len(frame)):
            if not ready[i]:
                anchor = None
                continue
            if anchor is None or high[i] >= high[anchor] or i-anchor > 100:
                anchor = i - high[i-199:i+1][::-1].argmax()
                stage = 0
                origin = None
            if i-anchor < 10 or i-anchor > 100 or high[anchor] != peak[i]:
                continue
            if origin is None:
                start = i-199
                j = start + low[start:anchor].argmin()
                height = high[anchor] - low[j]
                if (anchor-j < 20 or height < .15*abs(low[j])
                        or not expanded[j:anchor+1].any()):
                    continue
                origin = j
            trough = anchor+1 + low[anchor+1:i+1].argmin()
            depth = (high[anchor] - low[trough]) / height
            if trough-anchor < 10 or not .236 <= depth <= .786 or stage == 3:
                continue
            rising = a[i] > a[i-1] and b[i] > b[i-1]
            early = rising and price[i] > max(a[i], b[i]) and momentum[i] > 0
            breakout = early and price[i] > resistance[i] and abs(a[i]-b[i]) <= .015*abs(price[i])
            confirmed = (rising and price[i] > a[i] > b[i] > s[i] > s[i-1]
                         and line[i] > 0 and a[i]-b[i] > a[i-1]-b[i-1])
            # A breakout can be the first qualifying close. Emit only the strongest stage.
            if stage == 2 and confirmed:
                stage = 3
            elif stage < 2 and breakout:
                stage = 2
            elif stage == 0 and early:
                stage = 1
            else:
                continue
            yield i, side, STAGES[stage-1]
