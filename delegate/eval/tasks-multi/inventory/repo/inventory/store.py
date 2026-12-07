import json
from pathlib import Path

from .models import Item


class Store:
    """Items kept in one JSON file: {"items": [{"sku": ..., "name": ..., "on_hand": ...}, ...]}."""

    def __init__(self, path):
        self.path = Path(path)
        self.items = {}
        if self.path.exists():
            for row in json.loads(self.path.read_text())["items"]:
                self.items[row["sku"]] = Item(row["sku"], row["name"], row["on_hand"])

    def save(self):
        rows = [{"sku": i.sku, "name": i.name, "on_hand": i.on_hand}
                for i in sorted(self.items.values(), key=lambda i: i.sku)]
        self.path.write_text(json.dumps({"items": rows}, indent=2))
