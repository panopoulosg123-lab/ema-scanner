"""Causal MACD-phase candidates. A partial pattern is never a completed count."""

import numpy as np
from wave1_macd_research import macd_pivots
from wave3_research import averages

WEIGHTS = dict(
    structure=25,
    multiframe=20,
    macd=15,
    price_fib=10,
    averages=10,
    channels=5,
    rsi=5,
    alternation=5,
    time_fib=5,
)
RATIOS = (1.618, 2.618, 4.236)


def rank(scenarios):
    """Only rank fully assessed valid scenarios. Never impute unknown evidence."""

    def score(row):
        evidence = row["evidence"]
        if set(evidence) != set(WEIGHTS) or any(
            not 0 <= v <= 1 for v in evidence.values()
        ):
            raise ValueError("Incomplete Elliott evidence")
        return sum(WEIGHTS[k] * v for k, v in evidence.items())

    return sorted(
        (dict(row, score=score(row)) for row in scenarios if row["valid"]),
        key=lambda r: r["score"],
        reverse=True,
    )


def impulse(p):
    """Signed coordinates. Overlap requires separate diagonal analysis."""
    z, a, b, c, d, e = p
    return z < b < a < c and a < d < c and e > c and c - b >= min(a - z, e - d)


def correction(macd, peak, extreme, ma, sign):
    near = bool(np.isfinite(peak) and abs(macd) <= 0.20 * peak)
    touch = bool(ma > 0 and sign * (extreme - ma) <= 0.01 * ma)
    return near, touch


def features(f):
    g = averages(f)
    change = f.Close.diff()
    gain = change.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    loss = (
        (-change.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    )
    g["rsi"] = 100 * gain / (gain + loss)
    return g


def analyze(f, g, points, i):
    # A new confirmed phase changes the count. Pivot dates are never signal dates.
    if len(points) < 3:
        return []
    out = []
    close = f.Close.to_numpy()
    hi, lo = f.High.to_numpy(), f.Low.to_numpy()
    m, h, r, e, b, ma = [
        g[k].to_numpy() for k in ("macd", "hist", "rsi", "e8", "e21", "e50")
    ]
    for n in (3, 4, 5, 6):
        if len(points) < n:
            continue
        last = points[-n:]
        known = last[-1][0]
        s = -last[0][1][0]
        ids = [q[1] for _, q in last]
        p = [s * q[2] for _, q in last]
        z, a, w = p[:3]
        if not z < w < a:
            continue
        lower = lo if s == 1 else -hi
        upper = hi if s == 1 else -lo
        direction = "LONG" if s == 1 else "SHORT"

        def emit(stage, **extra):
            out.append(
                dict(
                    Stage=stage,
                    Direction=direction,
                    Origin=str(f.index[ids[0]]),
                    MACD=float(m[i]),
                    **geometry(last, i),
                    **extra,
                )
            )

        def broke(level):
            return s * close[i] > level and not np.any(s * close[known:i] > level)

        if n == 3:
            if min(lower[ids[2] : i + 1]) < w:
                continue
            if known == i:
                emit("Wave 3 Watch")
            if broke(a):
                emit("Early Breakout", Level=float(s * a))
            # Expansion is recorded as raw evidence, with no arbitrary threshold.
            if (
                s * close[i] > a
                and s * (h[i] - h[i - 1]) > 0
                and s * (m[i] - m[i - 1]) > 0
            ):
                if (
                    i == known
                    or s * close[i - 1] <= a
                    or s * (h[i - 1] - h[i - 2]) <= 0
                    or s * (m[i - 1] - m[i - 2]) <= 0
                ):
                    emit("Wave 3 Momentum Expansion")
            for ratio in RATIOS:
                target = w + ratio * (a - z)
                if broke(target):
                    emit(f"Wave 3 ×{ratio}", Level=float(s * target))
            continue
        c = p[3]
        if c <= a:
            continue
        if n == 4:
            if min(lower[ids[3] : i + 1]) <= a:
                continue
            peak = max(abs(m[ids[2] : ids[3] + 1]))
            found = set()
            for j in range(ids[3] + 1, i + 1):
                flags = correction(m[j], peak, lower[j], ma[j], s)
                before = len(found)
                for flag, name in zip(flags, ("MACD", "SMA50")):
                    if flag and name not in found:
                        found.add(name)
                        if max(j, known) == i:
                            emit("Wave 4 " + name)
                if max(j, known) == i and before < 2 and len(found) == 2:
                    emit("Wave 4 MACD + SMA50")
            continue
        d = p[4]
        if not a < d < c:
            continue
        if n == 5:
            if min(lower[ids[4] : i + 1]) < d:
                continue
            if known == i:
                emit("Wave 5 MACD cross")
            # A break of the high/low of the wave-4 pivot bar is reported explicitly.
            level = upper[ids[4]]
            if broke(level):
                emit("Wave 5 pivot break", Level=float(s * level))
            aligned = (s * (e[known : i + 1] - b[known : i + 1]) > 0) & (
                s * (b[known : i + 1] - ma[known : i + 1]) > 0
            )
            if aligned[-1] and not aligned[:-1].any():
                emit("Wave 5 EMA")
            if (
                aligned[-1]
                and s * close[i] > level
                and not (aligned[:-1] & (s * close[known:i] > level)).any()
            ):
                emit("Wave 5 MACD + pivot + EMA")
            for ratio in RATIOS:
                if broke(d + ratio * (a - z)):
                    emit(f"Wave 5 ×{ratio}", Level=float(s * (d + ratio * (a - z))))
        elif known == i and impulse(p):
            divergent = [
                k
                for k, x in (("MACD", m), ("Histogram", h), ("RSI", r))
                if s * (x[ids[5]] - x[ids[3]]) < 0
            ]
            if divergent:
                emit("Wave 5 exhaustion", Divergences=", ".join(divergent))
                out[-1]["Direction"] = "SHORT" if s == 1 else "LONG"
    for row in out:
        s = 1 if row["Direction"] == "LONG" else -1
        measures = [
            m[i] - m[i - 1],
            h[i] - h[i - 1],
            r[i] - r[i - 1],
            e[i] - e[i - 1],
            (e[i] - b[i]) - (e[i - 1] - b[i - 1]),
        ]
        if np.isfinite(measures).all():
            power = sum(int(s * v > 0) for v in measures)
            if power >= 2:
                row["Momentum"] = f"{power}/5"
    return out


def events(f, latest=False):
    g = features(f)
    from wave3_research import pivots as price_pivots

    inner = price_pivots(f, 1)
    pivots = macd_pivots(f)
    points = []
    for i in range(len(f)):
        if i in pivots:
            points.append((i, pivots[i]))
        if not latest or i == len(f) - 1:
            for row in analyze(f, g, points, i):
                yield i, row
            for row in subcounts(f, points, i, inner):
                yield i, row
            for row in wave_c(f, g, points, i):
                yield i, row


def geometry(points, i):
    """Raw geometry only. No proximity score without a tolerance."""
    if len(points) < 3:
        return {}
    s = -points[0][1][0]
    x = [q[1] for _, q in points]
    p = [s * q[2] for _, q in points]
    if not p[0] < p[2] < p[1]:
        return {}
    length = p[1] - p[0]
    info = {
        "Retracement2": (p[1] - p[2]) / length,
        "Time2/1": (x[2] - x[1]) / (x[1] - x[0]),
    }
    if len(p) >= 4:
        info["Wave3/1"] = (p[3] - p[2]) / length
        info["Time3/1"] = (x[3] - x[2]) / (x[1] - x[0])
    if len(p) >= 5 and p[3] > p[2]:
        info["Retracement4"] = (p[3] - p[4]) / (p[3] - p[2])
        info["Time4/2"] = (x[4] - x[3]) / (x[2] - x[1])
    for a, b, c in ((0, 2, 1), (1, 3, 2), (2, 4, 3)):
        if len(p) <= b:
            continue
        slope = (p[b] - p[a]) / (x[b] - x[a])
        info[f"Channel{a}-{b}"] = s * (p[b] + slope * (i - x[b]))
        info[f"Parallel{c}"] = s * (p[c] + slope * (i - x[c]))
    return info


def subcounts(f, points, i, inner):
    """Test internal paths only with confirmed pivots available at this close."""
    from wave3_subwaves import path_for, five_valid, abc_valid

    for n in (3, 6):
        if len(points) < n:
            continue
        chunk = points[-n:]
        s = -chunk[0][1][0]
        p = [s * q[2] for _, q in chunk]
        z, a, b = p[:3]
        if not z < b < a:
            continue
        side = "LONG" if s == 1 else "SHORT"
        _, start = chunk[-1]
        swings = [q for j, q in inner.items() if j <= i and q[1] > start[1]]
        origin = str(f.index[chunk[0][1][1]])
        if n == 3:
            if len(swings) >= 2:
                u, v = swings[:2]
                if u[0] == s and v[0] == -s and b < s * v[2] < s * u[2]:
                    low = f.Low if s == 1 else -f.High
                    if min(s * low.iloc[start[1] : i + 1]) < b:
                        continue
                    level = max(a, s * u[2])
                    known = max(chunk[-1][0], v[1] + 1)
                    if (
                        s * f.Close.iloc[i] > level
                        and not (s * f.Close.iloc[known:i] > level).any()
                    ):
                        yield dict(
                            Stage="Wave 3/3 candidate",
                            Origin=origin,
                            Direction=side,
                            Level=s * level,
                        )
        elif chunk[-1][0] == i:
            c, d, e = p[3:]
            if not (a < d < c and d < e and c - b >= min(a - z, e - d)):
                continue
            available = [q for j, q in inner.items() if j <= i]
            pack = (available, [q[1] for q in available])

            def path(j, legs):
                return path_for(
                    pack, chunk[j][1], chunk[j + 1][1], s if j % 2 == 0 else -s, legs
                )

            fifth, exact = path(4, 5)
            if not exact or not five_valid(fifth):
                continue
            info = dict(Origin=origin, Direction="SHORT" if s == 1 else "LONG")
            if e <= c:
                yield dict(**info, Stage="Failed fifth candidate")
            else:
                one, three, five = a - z, c - b, e - d
                extensions = []
                for name, leg, ref in (
                    ("1", one, three),
                    ("3", three, one),
                    ("5", five, one),
                ):
                    extensions.extend(
                        f"{name} ×{ratio}" for ratio in RATIOS if leg >= ratio * ref
                    )
                if extensions:
                    yield dict(
                        **info,
                        Stage="Completed impulse extensions",
                        Extensions=", ".join(extensions),
                        Correction2=abc_valid(path(1, 3)[0])[1],
                        Correction4=abc_valid(path(3, 3)[0])[1],
                    )


def wave_c(f, g, points, i):
    """ABC after a completed impulse. Equality C=A is a reference, never a filter."""
    for size in (8, 9):
        if len(points) < size:
            continue
        last = points[-size:]
        s = -last[5][1][0]
        p = [s * q[2] for _, q in last]
        if not impulse([-v for v in p[:6]]):
            continue
        z, a, b = p[5:8]
        if not z < b < a:
            continue
        known = last[7][0]
        target = b + a - z
        meta = dict(Origin=str(f.index[last[5][1][1]]), Level=float(s * target))
        side = "LONG" if s == 1 else "SHORT"
        if size == 8:
            lower = f.Low if s == 1 else f.High
            if (s * lower.iloc[last[7][1][1] : i + 1] < b).any():
                continue
            if i == known:
                yield dict(**meta, Stage="Wave C Watch", Direction=side)
            if (
                s * f.Close.iloc[i] >= target
                and not (s * f.Close.iloc[known:i] >= target).any()
            ):
                yield dict(**meta, Stage="Wave C = A", Direction=side)
        elif last[8][0] == i and p[8] > a:
            x, y = last[6][1][1], last[8][1][1]
            div = [
                k
                for k in ("macd", "hist", "rsi")
                if s * (g[k].iloc[y] - g[k].iloc[x]) < 0
            ]
            yield dict(
                **meta,
                Stage=(
                    "ABC candidate • C exhaustion"
                    if div
                    else "ABC candidate • C phase end"
                ),
                Divergences=", ".join(div),
                Direction="SHORT" if s == 1 else "LONG",
            )
