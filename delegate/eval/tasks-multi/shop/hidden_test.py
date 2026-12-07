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


class Hidden(Base):
    def test_no_code_receipt_unchanged(self):
        from shop.receipt import render
        c = Cart()
        c.add("apple", 2)
        self.assertEqual(render(c, "8.25").splitlines(), [
            "apple x2                  2.40", "Subtotal                  2.40", "Tax                       0.20",
            "Total                     2.60"])

    def test_fixed_code_capped_at_subtotal(self):
        from shop import pricing
        from shop.codes import load_codes
        codes = load_codes(self.write_codes([{"code": "BIG", "kind": "fixed", "value": 5000}]))
        c = Cart()
        c.add("apple", 1)
        c.apply_code("big", codes, D(2026, 3, 1))
        self.assertEqual((pricing.discount(c), pricing.total(c, "10")), (120, 0))

    def test_hundred_percent_and_half_up(self):
        from shop import pricing
        from shop.codes import load_codes
        codes = load_codes(self.write_codes([{"code": "ALL", "kind": "percent", "value": 100},
                                             {"code": "HALF", "kind": "percent", "value": 50}]))
        c = Cart()
        c.add("pear", 1)
        c.apply_code("HALF", codes, D(2026, 3, 1))
        self.assertEqual(pricing.discount(c), 48)               # 47.5 -> 48
        d = Cart()
        d.add("pear", 1)
        d.apply_code("ALL", codes, D(2026, 3, 1))
        self.assertEqual(pricing.total(d, "10"), 0)

    def test_min_subtotal_boundary(self):
        from shop import pricing
        c = Cart()
        c.add("melon", 4)
        c.add("apple", 1)                                       # 1920
        c.apply_code("FIVE", self.codes(), D(2026, 3, 1))
        self.assertEqual(pricing.discount(c), 0)
        c.add("apple", 1)                                       # 2040
        self.assertEqual(pricing.discount(c), 500)

    def test_discount_line_absent_when_below_minimum(self):
        from shop.receipt import render
        c = Cart()
        c.add("apple", 1)
        c.apply_code("FIVE", self.codes(), D(2026, 3, 1))
        self.assertNotIn("Discount", render(c, "0"))

    def test_failed_apply_leaves_cart_without_code(self):
        c = Cart()
        c.add("apple", 1)
        with self.assertRaises(ShopError):
            c.apply_code("OLD", self.codes(), D(2026, 3, 1))
        c.apply_code("TEN", self.codes(), D(2026, 3, 1))
        self.assertEqual(c.code.code, "TEN")

    def test_cli_without_code_needs_no_codes_file(self):
        code, out = self.cli("--codes", str(Path(self.tmp.name) / "missing.json"), "apple=1")
        self.assertEqual(code, 0)

    def test_bool_value_refused(self):
        from shop.codes import load_codes
        with self.assertRaises(ShopError):
            load_codes(self.write_codes([{"code": "A", "kind": "percent", "value": True}]))
