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


class Hidden(Base):
    def test_bad_reserve_inputs(self):
        s = self.stocked()
        for args in [("A", "o1", 0), ("A", "o1", -1), ("B", "o1", 1)]:
            with self.subTest(args=args), self.assertRaises(service.StockError):
                service.reserve(s, *args)
        self.assertEqual(s.items["A"].reserved, {})

    def test_ship_more_than_reserved_changes_nothing(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 2)
        with self.assertRaises(service.StockError):
            service.ship(s, "A", 3, order="o1")
        with self.assertRaises(service.StockError):
            service.ship(s, "A", 1, order="nope")
        self.assertEqual((s.items["A"].on_hand, s.items["A"].reserved), (10, {"o1": 2}))

    def test_full_ship_saves_empty_reservations(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 2)
        service.ship(s, "A", 2, order="o1")
        self.assertEqual(json.loads(self.path.read_text())["items"][0]["reserved"], [])

    def test_old_file_saved_again_gets_reserved_list(self):
        self.path.write_text(json.dumps({"items": [{"sku": "A", "name": "Apple", "on_hand": 4}]}))
        s = Store(self.path)
        service.reserve(s, "A", "o9", 1)
        self.assertEqual(json.loads(self.path.read_text())["items"][0]["reserved"], [{"order": "o9", "qty": 1}])

    def test_report_without_reservations(self):
        s = self.stocked(5)
        from inventory.report import stock_report
        self.assertEqual(stock_report(s).splitlines()[1], f"{'A':<8}{'Apple':<20}{5:>8}{0:>9}{5:>10}")

    def test_cli_plain_ship_respects_reservations(self):
        self.stocked(5)
        self.cli("reserve", "A", "o1", "4")
        self.assertEqual(self.cli("ship", "A", "2")[0], 1)
        self.assertEqual(self.cli("ship", "A", "1")[0], 0)
        self.assertEqual(Store(self.path).items["A"].on_hand, 4)

    def test_release_keeps_other_orders(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 2)
        service.reserve(s, "A", "o2", 3)
        service.release(s, "A", "o1")
        self.assertEqual(Store(self.path).items["A"].reserved, {"o2": 3})
