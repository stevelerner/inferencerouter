import json, sqlite3, tempfile, unittest
from pathlib import Path

from inventory import service
from inventory.store import Store, import_json


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "inv.db"
        self.stores = []

    def tearDown(self):
        for s in self.stores:
            s.close()
        self.tmp.cleanup()

    def open(self):
        s = Store(self.db)
        self.stores.append(s)
        return s


class SqliteStore(Base):
    def test_round_trip(self):
        s = self.open()
        service.add_item(s, "A1", "Widget")
        service.receive(s, "A1", 10)
        service.reserve(s, "A1", "o-2", 3)
        service.reserve(s, "A1", "o-1", 2)
        s2 = self.open()
        item = s2.items["A1"]
        self.assertEqual((item.name, item.on_hand, item.reserved, item.available), ("Widget", 10, {"o-1": 2, "o-2": 3}, 5))

    def test_is_sqlite_with_tables(self):
        s = self.open()
        service.add_item(s, "A1", "Widget")
        con = sqlite3.connect(self.db)
        tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        con.close()
        self.assertTrue({"items", "reservations", "movements"} <= tables)

    def test_movements(self):
        s = self.open()
        service.add_item(s, "A1", "Widget")
        service.receive(s, "A1", 10)
        service.reserve(s, "A1", "o-1", 4)
        service.ship(s, "A1", 1, "o-1")
        service.release(s, "A1", "o-1")
        service.ship(s, "A1", 2)
        self.assertEqual(self.open().movements("A1"), [
            ("receive", "A1", 10, None), ("reserve", "A1", 4, "o-1"), ("ship", "A1", 1, "o-1"),
            ("release", "A1", 3, "o-1"), ("ship", "A1", 2, None)])

    def test_import_json(self):
        old = Path(self.tmp.name) / "old.json"
        old.write_text(json.dumps({"items": [
            {"sku": "B2", "name": "Bolt", "on_hand": 7, "reserved": [{"order": "x", "qty": 2}]},
            {"sku": "C3", "name": "Cog", "on_hand": 1}]}))
        s = self.open()
        self.assertEqual(import_json(s, old), 2)
        s2 = self.open()
        self.assertEqual(s2.items["B2"].reserved, {"x": 2})
        self.assertEqual(s2.items["C3"].on_hand, 1)
        self.assertEqual(s2.movements(), [])
