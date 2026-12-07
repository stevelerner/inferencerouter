import contextlib, io, json, sqlite3, tempfile, unittest
from pathlib import Path

from inventory import report, service
from inventory.cli import main
from inventory.store import Store, import_json


class Hidden(unittest.TestCase):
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

    def stocked(self):
        s = self.open()
        service.add_item(s, "A1", "Widget")
        service.receive(s, "A1", 5)
        return s

    def test_failed_operations_record_nothing(self):
        s = self.stocked()
        for call in (lambda: service.ship(s, "A1", 9), lambda: service.reserve(s, "A1", "o", 6),
                     lambda: service.release(s, "A1", "nope"), lambda: service.receive(s, "A1", 0),
                     lambda: service.ship(s, "A1", 1, "nope")):
            with self.assertRaises(service.StockError):
                call()
        service.receive(s, "A1", 1)
        self.assertEqual(self.open().movements(), [("receive", "A1", 5, None), ("receive", "A1", 1, None)])
        self.assertEqual(self.open().items["A1"].on_hand, 6)

    def test_add_item_records_nothing_and_filters_by_sku(self):
        s = self.stocked()
        service.add_item(s, "B2", "Bolt")
        service.receive(s, "B2", 3)
        self.assertEqual(s.movements("B2"), [("receive", "B2", 3, None)])
        self.assertEqual(len(s.movements()), 2)

    def test_release_then_ship_persisted(self):
        s = self.stocked()
        service.reserve(s, "A1", "o-1", 2)
        service.release(s, "A1", "o-1")
        s2 = self.open()
        self.assertEqual(s2.items["A1"].reserved, {})
        con = sqlite3.connect(self.db)
        self.assertEqual(con.execute("SELECT COUNT(*) FROM reservations").fetchone()[0], 0)
        con.close()

    def test_deleted_reservation_partial_ship(self):
        s = self.stocked()
        service.reserve(s, "A1", "o-1", 3)
        service.ship(s, "A1", 1, "o-1")
        self.assertEqual(self.open().items["A1"].reserved, {"o-1": 2})

    def test_import_clash_imports_nothing(self):
        s = self.stocked()
        old = Path(self.tmp.name) / "old.json"
        old.write_text(json.dumps({"items": [{"sku": "Z9", "name": "Zip", "on_hand": 1},
                                             {"sku": "A1", "name": "Other", "on_hand": 99}]}))
        with self.assertRaises(service.StockError):
            import_json(s, old)
        s2 = self.open()
        self.assertEqual(sorted(s2.items), ["A1"])
        self.assertEqual(s2.items["A1"].on_hand, 5)

    def test_history_empty_and_unknown(self):
        s = self.open()
        service.add_item(s, "A1", "Widget")
        self.assertEqual(report.history(s, "A1"), "")
        with self.assertRaises(service.StockError):
            report.history(s, "nope")

    def test_cli_default_db_name_and_errors(self):
        import os
        cwd = os.getcwd()
        os.chdir(self.tmp.name)
        try:
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["add", "A1", "Widget"]), 0)
                self.assertEqual(main(["ship", "A1", "1"]), 1)
            self.assertTrue(Path(self.tmp.name, "inventory.db").exists())
        finally:
            os.chdir(cwd)
