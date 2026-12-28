"""Closed-bar voting. Each route owns only its own frames in its snapshot."""

from collections import defaultdict

FRAMES = {"H4": 10, "1D": 10, "1W": 5, "1M": 3}
SIDES = ("LONG", "SHORT")


def advance(old, bars, events):
    """bars contains the last ten actual close labels, not wall-clock intervals."""
    if not bars:
        return old
    date = bars[-1]
    votes = {k: v for k, v in old.items() if v.get("blocked") or v["date"] in bars}
    grouped = defaultdict(list)
    for family, side, stage in events:
        grouped[family].append((side, stage))
    for family, hits in grouped.items():
        sides = {side for side, _ in hits}
        # A later feed in a repeat scan can add an opposite on the same bar.
        previous = votes.get(family, {})
        same = previous.get("date") == date
        stages = {name for _, name in hits}
        if same:
            sides.update(previous["sides"])
            stages.update(previous["stages"])
        if family == "ROBLOX" and "roblox26_re_breakout" in stages:
            sides.discard("STOP")
        if "CANCEL" in sides and not sides.intersection(SIDES):
            votes.pop(family, None)
        elif "STOP" in sides or (
            previous.get("blocked") and not stages & {"roblox26_re_breakout", "roblox"}
        ):
            votes[family] = dict(
                date=date, sides=["STOP"], stages=sorted(stages), blocked=True
            )
        else:
            sides.discard("CANCEL")
            votes[family] = dict(date=date, sides=sorted(sides), stages=sorted(stages))
    return votes


def assess(states, multi=False):
    result = {s: {} for s in SIDES}
    for tf, state in states.items():
        bars = state["bars"]
        valid = bars[-FRAMES[tf] :] if multi else bars
        for family, v in state["votes"].items():
            if (
                v["date"] not in valid
                or len(v["sides"]) != 1
                or v["sides"][0] not in SIDES
            ):
                continue
            result[v["sides"][0]][tf + "/" + family] = v
    return result


def describe(view, multi=False):
    lines = []
    conflict = all(view.values())
    for side in SIDES:
        items = view[side]
        frames = {k.split("/")[0] for k in items}
        count = len(items)
        if count < 2 or (multi and len(frames) < 2):
            continue
        label = f"{side} {count}"
        if conflict:
            label += " ⚠️ Σύγκρουση"
        if len(frames) == 4:
            label += " 4/4"
        if not multi:
            by_date = defaultdict(list)
            for k, v in items.items():
                by_date[v["date"]].append(k)
            for date, keys in sorted(by_date.items()):
                if len(keys) >= 2:
                    label += f" • ίδιο κερί {date} ({len(keys)})"
        lines.append(label)
    if not lines:
        return ""
    for side, items in view.items():
        if items:
            names = [
                k + " (" + ", ".join(v["stages"]) + ")"
                for k, v in sorted(items.items())
            ]
            lines.append(side + " " + " · ".join(names))
    return " | ".join(lines)


def changes(before, after, multi=False):
    was, now = describe(before, multi), describe(after, multi)
    if not (was or now):
        return []
    out = []
    if not was:
        out.append("Έναρξη")
    if not now:
        out.append("Λήξη")
    if all(before.values()) != all(after.values()):
        out.append("Σύγκρουση" if all(after.values()) else "Επίλυση")
    for s in SIDES:
        a, b = before[s], after[s]
        if len(a) != len(b):
            out.append(s + (" ενίσχυση" if len(b) > len(a) else " εξασθένηση"))
        elif set(a) != set(b):
            out.append(s + " αλλαγή σύνθεσης")
        if set(a) & set(after[SIDES[1 - SIDES.index(s)]]):
            out.append("Αντιστροφή " + s)
        for k in sorted(a.keys() & b.keys()):
            if a[k]["stages"] != b[k]["stages"]:
                ordered = (
                    ("wave3_early", "wave3_breakout", "wave3_confirmed"),
                    ("macd25_approach", "macd25_hook", "macd25_breakout"),
                    (
                        "roblox26_first_warning",
                        "roblox26_final_warning",
                        "roblox",
                        "roblox26_confirmed",
                    ),
                )
                upgrade = any(
                    seq.index(x) < seq.index(y)
                    for seq in ordered
                    for x in a[k]["stages"]
                    if x in seq
                    for y in b[k]["stages"]
                    if y in seq
                )
                out.append(("Αναβάθμιση " if upgrade else "Μεταβολή σταδίου ") + k)
    if "ίδιο κερί" in now and "ίδιο κερί" not in was:
        out.append("Ίδιο κερί")
    if "4/4" in now and "4/4" not in was:
        out.append("Πλήρης ευθυγράμμιση")
    return out
