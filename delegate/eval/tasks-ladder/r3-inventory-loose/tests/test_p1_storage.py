import contextlib, io, json, tempfile, unittest
from pathlib import Path

from inventory import service
from inventory.cli import main
from inventory.models import Item
from inventory.store import Store


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "db.json"

    def tearDown(self):
        self.tmp.cleanup()

    def stocked(self, qty=10):
        s = Store(self.path)
        service.add_item(s, "A", "Apple")
        service.receive(s, "A", qty)
        return s

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", str(self.path), *args])
        return code, out.getvalue()


class Storage(Base):
    def test_new_item_has_no_reservations(self):
        item = Item("A", "Apple", 5)
        self.assertEqual(item.reserved, {})
        self.assertEqual(item.available, 5)

    def test_available_subtracts_reservations(self):
        self.assertEqual(Item("A", "Apple", 10, {"o1": 3, "o2": 2}).available, 5)

    def test_reservations_saved_sorted_by_order_and_loaded(self):
        s = Store(self.path)
        s.items["A"] = Item("A", "Apple", 10, {"o2": 2, "o1": 3})
        s.save()
        row = json.loads(self.path.read_text())["items"][0]
        self.assertEqual(row["reserved"], [{"order": "o1", "qty": 3}, {"order": "o2", "qty": 2}])
        self.assertEqual(Store(self.path).items["A"].reserved, {"o1": 3, "o2": 2})

    def test_old_file_without_reservations_loads(self):
        self.path.write_text(json.dumps({"items": [{"sku": "A", "name": "Apple", "on_hand": 4}]}))
        item = Store(self.path).items["A"]
        self.assertEqual((item.on_hand, item.reserved, item.available), (4, {}, 4))
