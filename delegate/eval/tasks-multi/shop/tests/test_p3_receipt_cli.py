import contextlib, datetime, io, json, tempfile, unittest
from pathlib import Path

from shop.cart import Cart, ShopError
from shop.cli import main

D = datetime.date


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.codes_path = Path(self.tmp.name) / "codes.json"

    def tearDown(self):
        self.tmp.cleanup()

    def write_codes(self, rows):
        self.codes_path.write_text(json.dumps(rows))
        return self.codes_path

    def codes(self):
        from shop.codes import load_codes
        return load_codes(self.write_codes([
            {"code": "TEN", "kind": "percent", "value": 10},
            {"code": "FIVE", "kind": "fixed", "value": 500, "min_subtotal": 2000},
            {"code": "Old", "kind": "percent", "value": 50, "expires": "2026-01-31"}]))

    def cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(args))
        return code, out.getvalue()


class ReceiptAndCli(Base):
    def test_receipt_shows_discount(self):
        from shop.receipt import render
        c = Cart()
        c.add("grapes", 1)
        c.apply_code("TEN", self.codes(), D(2026, 3, 1))
        self.assertEqual(render(c, "10").splitlines(), [
            "grapes x1                 3.99",
            "Subtotal                  3.99",
            "Discount TEN             -0.40",
            "Tax                       0.36",
            "Total                     3.95"])

    def test_cli_with_code(self):
        self.codes()
        code, out = self.cli("--codes", str(self.codes_path), "--code", "ten", "--today", "2026-03-01", "grapes=1")
        self.assertEqual(code, 0)
        self.assertIn("Discount TEN             -0.40", out.splitlines())
        self.assertEqual(self.cli("--codes", str(self.codes_path), "--code", "old", "--today", "2026-03-01", "grapes=1")[0], 1)
