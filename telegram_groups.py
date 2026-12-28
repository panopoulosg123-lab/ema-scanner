"""Group by strategy, direction and interval. Acknowledge only accepted chunks."""
from collections import defaultdict


def deliver_groups(entries, sent, now, deliver, save, *, ordered=False):
    groups = defaultdict(dict)
    for title, key, text in entries:
        if key not in sent:
            groups[title][key] = text
    for title, rows in sorted(groups.items()):
        header = f"📡 {title}\n"
        batch = {}

        def flush():
            if batch:
                deliver(header + "\n".join(batch.values()))
                sent.update(dict.fromkeys(batch, now.isoformat()))
                save()
                batch.clear()

        size = len(header.encode("utf-16-le"))
        for key, text in (rows.items() if ordered else sorted(rows.items())):
            length = len(text.encode("utf-16-le")) + 2
            if size + length > 7600:
                flush()
                size = len(header.encode("utf-16-le"))
            if size + length > 7600:
                raise ValueError("Oversized Telegram row")
            batch[key] = text
            size += length
        flush()
