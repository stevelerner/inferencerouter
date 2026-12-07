import json
from pathlib import Path

from .models import Item


class Store:
    """Items kept in one JSON file: {"items": [{"sku": ..., "name": ..., "on_hand": ..., "reserved": [...]}, ...]}."""

    def __init__(self, path):
        self.path = Path(path)
        self.items = {}
        if self.path.exists():
            for row in json.loads(self.path.read_text())["items"]:
                reserved = {r["order"]: r["qty"] for r in row.get("reserved", [])}
                self.items[row["sku"]] = Item(row["sku"], row["name"], row["on_hand"], reserved)

    def save(self):
        rows = [{"sku": i.sku, "name": i.name, "on_hand": i.on_hand,
                 "reserved": [{"order": o, "qty": q} for o, q in sorted(i.reserved.items())]}
                for i in sorted(self.items.values(), key=lambda i: i.sku)]
        self.path.write_text(json.dumps({"items": rows}, indent=2))
