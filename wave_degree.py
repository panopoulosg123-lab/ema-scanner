"""Candidate Elliott counts. Daily triggers use only previously completed weeks/months."""
import pandas as pd

KEYS = ("degree_3_start", "degree_3_of_3", "degree_5_start", "degree_5_exhaustion")
LABELS = dict(zip(KEYS, ("Wave 3 Start", "Wave 3 of 3", "Wave 5 Start", "Wave 5 Exhaustion • MACD")))


def macd(c):
    return c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()


def events(f):
    if not f.index.is_monotonic_increasing or not f.index.is_unique:
        raise ValueError("Expected unique chronological bars")
    if len(f) < 150:
        return
    dates = f.index.to_period('W-SUN')
    months = f.index.to_period('M')
    w = f.groupby(dates).agg(dict(High='max', Low='min', Close='last'))
    wi = w.index.get_indexer(dates)
    monthly = macd(f.Close.groupby(months).last())
    trend = monthly.shift().reindex(months).to_numpy()
    turn = monthly.diff().shift().reindex(months).to_numpy()
    daily = macd(f.Close)
    hist = (daily - daily.ewm(span=9, adjust=False).mean()).to_numpy()
    for side in (1, -1):
        highs, lows = (w.High, w.Low) if side == 1 else (-w.Low, -w.High)
        top, bottom = (f.High, f.Low) if side == 1 else (-f.Low, -f.High)
        h, l = highs.to_numpy(), lows.to_numpy()
        lo = bottom.to_numpy()
        price = side * f.Close.to_numpy()
        strength = side * macd(w.Close).to_numpy()
        resistance = top.rolling(10).max().shift().to_numpy()
        # A pivot is visible only after two further weeks have closed.
        peak = (highs == highs.rolling(8).max().shift(-2)).to_numpy()
        trough = (lows == lows.rolling(8).min().shift(-2)).to_numpy()
        start = one = two = three = four = sub = sub2 = sub3 = sub4 = None
        fired = set()
        for i in range(1, len(f)):
            j = wi[i]
            p = j-3
            if j < 8:
                continue
            if j != wi[i-1]:
                if trough[p] and (start is None or l[p] <= l[start] or p-start > 104 or l[p] <= l[max(0,p-25):p+1].min()):
                    start = p
                    one = two = three = four = sub = sub2 = sub3 = sub4 = None
                    fired.clear()
                if start is None:
                    continue
                if peak[p] and p > start and two is None and (one is None or h[p] > h[one]):
                    one = p
                if one is not None and trough[p] and p > one and two is None:
                    rise = h[one]-l[start]
                    if (rise >= .10*abs(l[start]) and .15*rise <= h[one]-l[p] < rise
                            and l[p] == l[one+1:p+1].min()):
                        two = p
                    else:
                        start, one = p, None
                if two is not None and p > two and four is None:
                    if peak[p] and h[p] > h[one]:
                        if sub2 is None and (sub is None or h[p] > h[sub]):
                            sub = p
                        elif sub2 is not None and p > sub2 and h[p] > h[sub]:
                            if sub4 is None and (sub3 is None or h[p] > h[sub3]):
                                sub3 = p
                            elif sub4 is not None and p > sub4 and h[p] > h[sub3]:
                                if (three is None or h[p] > h[three]) and h[p]-l[two] >= h[one]-l[start]:
                                    three = p
                    if trough[p] and sub is not None and p > sub:
                        if sub3 is None and l[two] < l[p] <= h[sub]-.15*(h[sub]-l[two]):
                            if sub2 is None or l[p] < l[sub2]:
                                sub2 = p
                        elif three is None and sub3 is not None and p > sub3 and l[p] > h[sub]:
                            sub4 = p
                if three is not None and four is None and trough[p] and p > three and l[p] > h[one]:
                    four = p
            if two is None:
                continue
            if lo[i] <= l[two] and lo[i] > l[start] and three is None:
                # A deeper correction before the impulse completes can replace (2).
                two = sub = sub2 = sub3 = sub4 = None
                fired.clear()
                continue
            if lo[i] <= l[two] or j-two > 78 or (four is not None and lo[i] <= h[one]):
                start = one = two = three = four = sub = sub2 = sub3 = sub4 = None
                fired.clear()
                continue
            if j < 26:
                continue
            if four is not None and KEYS[3] not in fired:
                # The fifth wave must have made a new extreme in a completed week.
                if (j > four+1 and h[four+1:j].max() > h[three]
                        and strength[four+1:j].max() < strength[two:three+1].max()
                        and side*hist[i-1] >= 0 > side*hist[i]):
                    fired.add(KEYS[3])
                    yield i, -side, KEYS[3]
            if not (side*trend[i] > 0 or side*turn[i] > 0):
                continue
            if not (side*hist[i] > 0 and price[i] > resistance[i]):
                continue
            if four is not None:
                if KEYS[3] in fired:
                    continue
                key = KEYS[2]
            elif sub2 is not None:
                if sub3 is not None or lo[i] <= l[sub2] or l[sub2+1:j].min() <= l[sub2]:
                    continue
                key = KEYS[1]
            elif sub is None:
                key = KEYS[0]
            else:
                continue
            if key not in fired:
                fired.add(key)
                yield i, side, key
