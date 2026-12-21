"""Independent reversal detector; pass only completed OHLC bars."""
import numpy as np
from macd_mtf import macd

def reversals(frame, pivot_width=2):
    """Return breakout and higher-low confirmation events, mirrored for SHORT."""
    if pivot_width < 1:
        raise ValueError("pivot_width must be positive")
    f = frame.sort_index()
    if not f.index.is_unique:
        raise ValueError("duplicate bar timestamps")
    m = macd(f).m.to_numpy()
    events = []
    w = pivot_width
    for sign, direction in ((1, "LONG"), (-1, "SHORT")):
        low = (f.Low if sign == 1 else -f.High).to_numpy()
        high = (f.High if sign == 1 else -f.Low).to_numpy()
        close = sign * f.Close.to_numpy()
        lows, highs = [], []
        setup = None
        for i in range(2*w, len(f)):
            j = i-w
            is_low = low[j] < min(low[j-w:j]) and low[j] < min(low[j+1:j+w+1])
            is_high = high[j] > max(high[j-w:j]) and high[j] > max(high[j+1:j+w+1])
            if is_high:
                highs.append(j)
            if setup and low[i] < low[setup["bottom"]]:
                setup = None
            if is_low:
                lows.append(j)
                if setup and j > setup["bottom"] and low[j] > low[setup["bottom"]]:
                    setup["higher_low"] = j
                if len(lows) >= 3:
                    a,b,c = lows[-3:]
                    h1 = [h for h in highs if a<h<b]
                    h2 = [h for h in highs if b<h<c]
                    if h1 and h2:
                        p,q = h1[-1],h2[-1]
                        if low[a]>low[b]>low[c] and high[p]>high[q] and np.isfinite(m[b]) and np.isfinite(m[c]) and sign*m[c]>sign*m[b]:
                            setup = dict(bottom=c, level=high[q], pivot=q, broken=False, higher_low=None)
            if not setup:
                continue
            def emit(stage):
                events.append(dict(direction=direction, stage=stage, date=f.index[i].isoformat(), level=float(sign*setup["level"]), divergence_pivot=f.index[setup["bottom"]].isoformat(), price=float(f.Close.iloc[i])))
            if not setup["broken"] and close[i]>setup["level"]:
                setup["broken"]=True
                emit("BREAKOUT")
            if setup["broken"] and setup["higher_low"] is not None:
                emit("CONFIRMED")
                setup=None
    return sorted(events,key=lambda e:e["date"])
