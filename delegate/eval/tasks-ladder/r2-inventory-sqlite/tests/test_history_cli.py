import contextlib, io, json, tempfile, unittest
from pathlib import Path

from inventory.cli import main


class HistoryCli(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "inv.db")

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(["--db", self.db, *args])
        return code, out.getvalue(), err.getvalue()

    def test_history(self):
        self.cli("add", "A1", "Widget")
        self.cli("receive", "A1", "10")
        self.cli("reserve", "A1", "o-1", "4")
        self.cli("ship", "A1", "4", "--order", "o-1")
        code, out, _ = self.cli("history", "A1")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines(), [
            "receive     10",
            "reserve      4  o-1",
            "ship         4  o-1"])
        self.assertEqual(self.cli("history", "ZZ")[0], 1)

    def test_import_and_report(self):
        old = Path(self.tmp.name) / "old.json"
        old.write_text(json.dumps({"items": [{"sku": "B2", "name": "Bolt", "on_hand": 7,
                                              "reserved": [{"order": "x", "qty": 2}]}]}))
        code, out, _ = self.cli("import", str(old))
        self.assertEqual((code, out.strip()), (0, "imported 1 items"))
        code, out, _ = self.cli("report")
        self.assertEqual(out.splitlines()[1], "B2      Bolt                       7        2         5")
