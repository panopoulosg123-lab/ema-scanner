import pandas as pd


def signals(f, asset, group, pivot=5):
    c = f.Close
    m = (
        c.ewm(span=12, adjust=False).mean() - c.ewm(span=26, adjust=False).mean()
    ).to_numpy()
    d = c.diff()
    r = 100 - 100 / (
        1
        + d.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
        / (-d.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    )
    lo = f.Low.to_numpy()
    hi = f.High.to_numpy()
    states = []
    prev = None
    for i in range(2 * pivot, len(f)):
        j = i - pivot
        islow = lo[j] < min(lo[j - pivot : j]) and lo[j] < min(lo[j + 1 : i + 1])
        for st in states:
            if st.get("done"):
                continue
            a, h = st["a"], st["h"]
            if st.get("b") is not None and lo[i] < lo[st["b"]]:
                st["b"] = None
                st["hl"] = False
            if islow:
                if lo[j] < lo[h]:
                    st["failed"] = True
                if (
                    st.get("failed")
                    and lo[j] < lo[a]
                    and lo[j] < lo[h]
                    and m[j] > m[a]
                    and min(lo[j + 1 : i + 1]) >= lo[j]
                ):
                    if st.get("b") is None or lo[j] < lo[st["b"]]:
                        st.update(b=j, level=max(hi[a + 1 : j]), hl=False)
                elif st.get("b") is not None and j > st["b"] and lo[j] > lo[st["b"]]:
                    st["hl"] = True
        hits = [
            st
            for st in states
            if not st.get("done")
            and st.get("b") is not None
            and st.get("hl")
            and c.iloc[i] > st["level"]
        ]
        if hits:
            base = dict(
                confirmed_at=f.index[i],
                direction=1,
                asset=asset,
                group=group,
                timeframe="1D",
            )
            yield dict(
                base,
                strategy="Roblox MACD",
                patterns=[
                    dict(
                        anchor=str(f.index[st["a"]]),
                        hidden=str(f.index[st["h"]]),
                        low=str(f.index[st["b"]]),
                        level=float(st["level"]),
                    )
                    for st in hits
                ],
            )
            if any(
                r.iloc[max(0, st["b"] - 2) : st["b"] + 3].min()
                > r.iloc[max(0, st["a"] - 2) : st["a"] + 3].min()
                for st in hits
            ):
                yield dict(base, strategy="Roblox MACD + RSI")
            for st in hits:
                st["done"] = True
        states = [st for st in states if not st.get("done")]
        if islow:
            if prev is not None and lo[j] > lo[prev] and m[j] < m[prev]:
                states.append(dict(a=prev, h=j, failed=False, b=None, hl=False))
            prev = j
