import json
import sqlite3
from pathlib import Path

from .models import Item

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (sku TEXT PRIMARY KEY, name TEXT NOT NULL, on_hand INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS reservations (sku TEXT NOT NULL, order_id TEXT NOT NULL, qty INTEGER NOT NULL,
                                         PRIMARY KEY (sku, order_id));
CREATE TABLE IF NOT EXISTS movements (id INTEGER PRIMARY KEY AUTOINCREMENT, sku TEXT NOT NULL, kind TEXT NOT NULL,
                                      qty INTEGER NOT NULL, order_id TEXT);
"""


class Store:
    """Items kept in a SQLite database. `items` is loaded on open; save() writes items, reservations and the movements
    recorded since the last save in one transaction."""

    def __init__(self, path):
        self.path = Path(path)
        self.db = sqlite3.connect(self.path)
        self.db.executescript(SCHEMA)
        self.items, self._pending = {}, []
        for sku, name, on_hand in self.db.execute("SELECT sku, name, on_hand FROM items"):
            self.items[sku] = Item(sku, name, on_hand)
        for sku, order, qty in self.db.execute("SELECT sku, order_id, qty FROM reservations ORDER BY sku, order_id"):
            self.items[sku].reserved[order] = qty

    def record(self, kind, sku, qty, order=None):
        self._pending.append((sku, kind, qty, order))

    def save(self):
        with self.db:
            self.db.execute("DELETE FROM reservations")
            self.db.execute("DELETE FROM items")
            for i in sorted(self.items.values(), key=lambda i: i.sku):
                self.db.execute("INSERT INTO items VALUES (?, ?, ?)", (i.sku, i.name, i.on_hand))
                self.db.executemany("INSERT INTO reservations VALUES (?, ?, ?)",
                                    [(i.sku, o, q) for o, q in sorted(i.reserved.items())])
            self.db.executemany("INSERT INTO movements (sku, kind, qty, order_id) VALUES (?, ?, ?, ?)", self._pending)
        self._pending = []

    def discard(self):
        self._pending = []

    def movements(self, sku=None):
        q = "SELECT kind, sku, qty, order_id FROM movements" + (" WHERE sku = ?" if sku is not None else "") + " ORDER BY id"
        return list(self.db.execute(q, (sku,) if sku is not None else ()))

    def close(self):
        self.db.close()


def import_json(store, json_path):
    """Load items from the old JSON file format into store. A sku already in the store raises StockError; nothing is
    imported then. Saves; records no movements."""
    from .service import StockError
    rows = json.loads(Path(json_path).read_text())["items"]
    clash = sorted(r["sku"] for r in rows if r["sku"] in store.items)
    if clash:
        raise StockError(f"already in the store: {', '.join(clash)}")
    for row in rows:
        reserved = {r["order"]: r["qty"] for r in row.get("reserved", [])}
        store.items[row["sku"]] = Item(row["sku"], row["name"], row["on_hand"], reserved)
    store.save()
    return len(rows)
