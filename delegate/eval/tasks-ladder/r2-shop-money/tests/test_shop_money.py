import contextlib, datetime, io, json, tempfile, unittest
from pathlib import Path

from shop import cart as cart_mod, errors, pricing
from shop.cart import Cart, ShopError
from shop.catalog import PRICES
from shop.cli import main
from shop.codes import load_codes
from shop.money import Money
from shop.receipt import render

D = datetime.date


class ShopWithMoney(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.codes_path = Path(self.tmp.name) / "codes.json"
        self.codes_path.write_text(json.dumps([
            {"code": "TEN", "kind": "percent", "value": 10},
            {"code": "FIVE", "kind": "fixed", "value": 500, "min_subtotal": 2000}]))

    def tearDown(self):
        self.tmp.cleanup()

    def test_one_error_class(self):
        self.assertIs(cart_mod.ShopError, errors.ShopError)
        self.assertIs(ShopError, errors.ShopError)

    def test_prices_and_codes_are_money(self):
        self.assertEqual(PRICES["grapes"], Money(399, "USD"))
        codes = load_codes(self.codes_path)
        self.assertEqual(codes["FIVE"].value, Money(500))
        self.assertEqual(codes["FIVE"].min_subtotal, Money(2000))
        self.assertEqual(codes["TEN"].value, 10)
        self.assertEqual(codes["TEN"].min_subtotal, Money(0))

    def test_pricing_returns_money(self):
        c = Cart()
        c.add("grapes", 1)
        c.apply_code("ten", load_codes(self.codes_path), D(2026, 3, 1))
        self.assertEqual(pricing.subtotal(c), Money(399))
        self.assertEqual(pricing.discount(c), Money(40))
        self.assertEqual(pricing.tax(Money(359), "10"), Money(36))
        self.assertEqual(pricing.total(c, "10"), Money(395))
        self.assertEqual(pricing.subtotal(Cart()), Money(0))

    def test_receipt_text_unchanged(self):
        c = Cart()
        c.add("grapes", 1)
        c.apply_code("TEN", load_codes(self.codes_path), D(2026, 3, 1))
        self.assertEqual(render(c, "10").splitlines(), [
            "grapes x1                 3.99",
            "Subtotal                  3.99",
            "Discount TEN             -0.40",
            "Tax                       0.36",
            "Total                     3.95"])

    def test_cli_unchanged(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = main(["--rate", "8.25", "apple=2", "pear=1"])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().splitlines(), [
            "apple x2                  2.40",
            "pear x1                   0.95",
            "Subtotal                  3.35",
            "Tax                       0.28",
            "Total                     3.63"])
