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


class CartAndPricing(Base):
    def cart(self, **items):
        c = Cart()
        for sku, qty in items.items():
            c.add(sku, qty)
        return c

    def test_apply_code(self):
        c = self.cart(melon=2)
        c.apply_code(" ten ", self.codes(), D(2026, 3, 1))
        self.assertEqual(c.code.code, "TEN")
        with self.assertRaises(ShopError):
            c.apply_code("FIVE", self.codes(), D(2026, 3, 1))

    def test_unknown_and_expired_codes(self):
        with self.assertRaises(ShopError):
            self.cart(apple=1).apply_code("NOPE", self.codes(), D(2026, 3, 1))
        with self.assertRaises(ShopError):
            self.cart(apple=1).apply_code("OLD", self.codes(), D(2026, 2, 1))
        c = self.cart(apple=1)
        c.apply_code("old", self.codes(), D(2026, 1, 31))
        self.assertEqual(c.code.code, "OLD")

    def test_discounts_and_total(self):
        from shop import pricing
        c = self.cart(grapes=1)
        self.assertEqual(pricing.discount(c), 0)
        c.apply_code("TEN", self.codes(), D(2026, 3, 1))
        self.assertEqual(pricing.discount(c), 40)               # 39.9 rounds half up to 40
        self.assertEqual(pricing.total(c, "10"), 359 + 36)      # tax on the discounted amount
        small = self.cart(melon=2)
        small.apply_code("FIVE", self.codes(), D(2026, 3, 1))
        self.assertEqual(pricing.discount(small), 0)            # 900 < 2000 minimum
        small.add("melon", 3)
        self.assertEqual(pricing.discount(small), 500)
