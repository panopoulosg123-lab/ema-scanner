"""Independent daily divergence breakout. Input closed daily OHLC, plus optional live bar."""
import pandas as pd
from macd_mtf import macd

def pivots(frame, direction):
    sign = 1 if direction == "LONG" else -1
    m = macd(frame)
    hist = sign*m.h
    points = []
    start = None
    phase = None
    for i in range(len(frame)):
        if pd.isna(hist.iloc[i]) or hist.iloc[i] == 0:
            continue
        new = hist.iloc[i] > 0
        if phase is None:
            phase, start = new, i
            continue
        if new == phase:
            continue
        # Exclude the confirming crossover candle from the completed phase.
        segment = frame.iloc[start:i]
        values = (segment.High if sign==1 else -segment.Low) if phase else (segment.Low if sign==1 else -segment.High)
        stamp = values.idxmax() if phase else values.idxmin()
        points.append(dict(kind="peak" if phase else "trough", price=float(values.loc[stamp])* (1 if phase else 1), macd=float(sign*m.loc[stamp,"m"]), date=stamp, confirmed=frame.index[i]))
        phase,start=new,i
    return points

def setup(frame, direction):
    p = pivots(frame,direction)
    # Require three descending troughs and two descending peaks in transformed prices.
    if len(p)<5:
        return None
    for j in range(len(p)-1,3,-1):
        a,b,c,d,e=p[j-4:j+1]
        if [x["kind"] for x in (a,b,c,d,e)] != ["trough","peak","trough","peak","trough"]:
            continue
        if not (a["price"]>c["price"]>e["price"] and b["price"]>d["price"]):
            return None
        if not (c["macd"]<e["macd"]<0 and d["macd"]<0):
            return None
        sign=1 if direction=="LONG" else -1
        level=sign*d["price"]
        # Invalidate if a subsequent confirmed trough has superseded the setup.
        return dict(direction=direction,level=level,pivot=str(d["date"]),low_date=str(e["date"]),confirmed=e["confirmed"],invalidation=sign*e["price"])
    return None

def signals(closed, live=None):
    """live is a dict High/Low/Close/date for an unfinished daily bar."""
    result=[]
    for direction in ("LONG","SHORT"):
        s=setup(closed,direction)
        if not s:
            continue
        sign=1 if direction=="LONG" else -1
        level=sign*s["level"]
        after=closed.loc[closed.index>=s["confirmed"]]
        if after.empty:
            continue
        extremes=sign*(after.High if sign==1 else after.Low)
        adverse=sign*(after.Low if sign==1 else after.High)
        if (adverse<sign*s["invalidation"]).any():
            continue
        closes=sign*after.Close
        if closes.iloc[-1]>level and not (closes.iloc[:-1]>level).any():
            result.append(dict(s,kind="CONFIRMED",date=str(after.index[-1])))
        if extremes.iloc[-1]>level and not (extremes.iloc[:-1]>level).any():
            result.append(dict(s,kind="BREAKOUT",date=str(after.index[-1])))
        if live and not (extremes>level).any():
            if sign*live["High" if sign==1 else "Low"]>level and sign*live["Low" if sign==1 else "High"]>=sign*s["invalidation"]:
                result.append(dict(s,kind="BREAKOUT",date=str(live["date"])))
    return result
