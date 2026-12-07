import contextlib, datetime, io, json, tempfile, unittest
from pathlib import Path

from shop import pricing
from shop.cart import Cart, ShopError
from shop.cli import main
from shop.codes import load_codes
from shop.money import Money
from shop.receipt import render

D = datetime.date


class Hidden(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.codes_path = Path(self.tmp.name) / "codes.json"
        self.codes_path.write_text(json.dumps([
            {"code": "FIVE", "kind": "fixed", "value": 500, "min_subtotal": 2000},
            {"code": "BIG", "kind": "fixed", "value": 10000},
            {"code": "HALF", "kind": "percent", "value": 50}]))

    def tearDown(self):
        self.tmp.cleanup()

    def test_negative_str(self):
        self.assertEqual(str(Money(-5)), "-0.05")
        self.assertEqual(str(Money(-123456)), "-1234.56")
        self.assertEqual(str(Money(100000)), "1000.00")

    def test_ops_with_non_money(self):
        with self.assertRaises(TypeError):
            Money(1) + 1
        with self.assertRaises(TypeError):
            Money(1) * 1.5
        with self.assertRaises(TypeError):
            Money(1) * True
        self.assertNotEqual(Money(1), 1)

    def test_mixed_sub_and_compare(self):
        with self.assertRaises(ShopError):
            Money(1, "USD") - Money(1, "GBP")
        for op in ("__le__", "__gt__", "__ge__"):
            with self.assertRaises(ShopError, msg=op):
                getattr(Money(1, "USD"), op)(Money(2, "EUR"))
        self.assertTrue(Money(3) > Money(2) >= Money(2))

    def test_currency_kept(self):
        self.assertEqual((Money(1, "EUR") * 2).currency, "EUR")
        self.assertEqual(Money(1000, "EUR").percent(10), Money(100, "EUR"))
        self.assertEqual(Money(-250).percent(1), Money(-3))     # half up away from zero, like Decimal ROUND_HALF_UP

    def test_min_subtotal_and_cap(self):
        codes = load_codes(self.codes_path)
        c = Cart()
        c.add("melon", 4)
        c.apply_code("five", codes, D(2026, 1, 1))
        self.assertEqual(pricing.discount(c), Money(0))
        c.add("melon", 1)
        self.assertEqual(pricing.discount(c), Money(500))
        c2 = Cart()
        c2.add("pear", 1)
        c2.apply_code("BIG", codes, D(2026, 1, 1))
        self.assertEqual(pricing.discount(c2), Money(95))
        self.assertEqual(pricing.total(c2, "8"), Money(0))

    def test_receipts_unchanged(self):
        codes = load_codes(self.codes_path)
        c = Cart()
        c.add("pear", 1)
        c.apply_code("BIG", codes, D(2026, 1, 1))
        self.assertEqual(render(c, "8").splitlines(), [
            "pear x1                   0.95", "Subtotal                  0.95", "Discount BIG             -0.95",
            "Tax                       0.00", "Total                     0.00"])
        c = Cart()
        c.add("melon", 5)
        c.add("apple", 1)
        c.apply_code("five", codes, D(2026, 1, 1))
        self.assertEqual(render(c, "8.25").splitlines(), [
            "apple x1                  1.20", "melon x5                 22.50", "Subtotal                 23.70",
            "Discount FIVE            -5.00", "Tax                       1.54", "Total                    20.24"])
        c = Cart()
        c.add("apple", 1)
        c.apply_code("FIVE", codes, D(2026, 1, 1))          # below the minimum: no discount row
        self.assertNotIn("Discount", render(c, "0"))

    def test_bad_codes_file(self):
        self.codes_path.write_text(json.dumps([{"code": "X", "kind": "fixed", "value": True}]))
        with self.assertRaises(ShopError):
            load_codes(self.codes_path)

    def test_cli_error(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err), contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(main(["kiwi=1"]), 1)
        self.assertIn("unknown item", err.getvalue())
