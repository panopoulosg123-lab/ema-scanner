"""Prepare a rotating, category-balanced list for all workers."""
import json
import os
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from scanner import expanded_universe

def select_assets(items, limit, slot):
    groups = defaultdict(list)
    for item in items:
        groups[item[0]].append(item)
    # Allocate proportional capacity, reserving space for every small group.
    quotas = {k: min(len(v), max(1, limit * len(v) // len(items))) for k, v in groups.items()}
    while sum(quotas.values()) > limit:
        k = max(quotas, key=quotas.get)
        quotas[k] -= 1
    while sum(quotas.values()) < min(limit, len(items)):
        k = max(groups, key=lambda k: len(groups[k]) - quotas[k])
        quotas[k] += 1
    selected = []
    for k, group in groups.items():
        n = quotas[k]
        start = (slot * n) % len(group)
        selected.extend(group[(start+i) % len(group)] for i in range(n))
    return selected

if __name__ == "__main__":
    limit = max(1, int(os.environ.get("SCAN_TARGET", "2000")))
    universe = expanded_universe()
    if not universe:
        raise SystemExit("No assets available for this scan")
    slot = int(datetime.now(timezone.utc).timestamp() // 3600)
    items = select_assets(universe, limit, slot)
    path = Path("manifest") / "assets.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    print(f"Discovered by category: {dict(Counter(x[0] for x in universe))}")
    print(f"Selected by category: {dict(Counter(x[0] for x in items))}")
    print(f"Prepared {len(items)} assets for 18 workers")
