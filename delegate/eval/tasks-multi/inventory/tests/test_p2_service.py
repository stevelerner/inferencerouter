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


class Reservations(Base):
    def test_reserve_reduces_available(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 4)
        self.assertEqual((s.items["A"].reserved, s.items["A"].available), ({"o1": 4}, 6))

    def test_reserve_more_than_available_fails_and_changes_nothing(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 8)
        with self.assertRaises(service.StockError):
            service.reserve(s, "A", "o2", 3)
        self.assertEqual(s.items["A"].reserved, {"o1": 8})

    def test_reserving_again_for_an_order_adds(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 2)
        service.reserve(s, "A", "o1", 3)
        self.assertEqual(s.items["A"].reserved, {"o1": 5})

    def test_release(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 4)
        service.release(s, "A", "o1")
        self.assertEqual(s.items["A"].available, 10)
        with self.assertRaises(service.StockError):
            service.release(s, "A", "o1")

    def test_ship_without_order_uses_only_available_stock(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 8)
        with self.assertRaises(service.StockError):
            service.ship(s, "A", 3)
        service.ship(s, "A", 2)
        self.assertEqual((s.items["A"].on_hand, s.items["A"].reserved), (8, {"o1": 8}))

    def test_ship_for_an_order_uses_its_reservation(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 4)
        service.ship(s, "A", 3, order="o1")
        self.assertEqual((s.items["A"].on_hand, s.items["A"].reserved), (7, {"o1": 1}))
        service.ship(s, "A", 1, order="o1")
        self.assertEqual(s.items["A"].reserved, {})
        with self.assertRaises(service.StockError):
            service.ship(s, "A", 1, order="o1")

    def test_changes_are_saved(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 4)
        self.assertEqual(Store(self.path).items["A"].reserved, {"o1": 4})
