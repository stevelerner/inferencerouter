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


class ReportAndCli(Base):
    def test_report_columns(self):
        s = self.stocked()
        service.reserve(s, "A", "o1", 3)
        from inventory.report import stock_report
        lines = stock_report(s).splitlines()
        self.assertEqual(lines[0], f"{'SKU':<8}{'NAME':<20}{'ON HAND':>8}{'RESERVED':>9}{'AVAILABLE':>10}")
        self.assertEqual(lines[1], f"{'A':<8}{'Apple':<20}{10:>8}{3:>9}{7:>10}")

    def test_cli_reserve_ship_release(self):
        self.stocked()
        self.assertEqual(self.cli("reserve", "A", "o1", "4")[0], 0)
        self.assertEqual(self.cli("ship", "A", "3", "--order", "o1")[0], 0)
        self.assertEqual(Store(self.path).items["A"].reserved, {"o1": 1})
        self.assertEqual(self.cli("release", "A", "o1")[0], 0)
        self.assertEqual(self.cli("release", "A", "o1")[0], 1)
        code, out = self.cli("report")
        self.assertEqual((code, out.splitlines()[1].split()), (0, ["A", "Apple", "7", "0", "7"]))

    def test_cli_reserve_too_many_fails(self):
        self.stocked(2)
        self.assertEqual(self.cli("reserve", "A", "o1", "3")[0], 1)
