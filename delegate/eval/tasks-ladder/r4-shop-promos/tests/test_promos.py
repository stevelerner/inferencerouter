import contextlib, io, json, tempfile, unittest
from pathlib import Path

from shop import pricing
from shop.cart import Cart, ShopError
from shop.cli import main
from shop.promos import load_promos
from shop.receipt import render

ROWS = [
    {"name": "3 for 2 apples", "kind": "multibuy", "sku": "apple", "buy": 3, "pay": 2},
    {"name": "lunch", "kind": "bundle", "items": {"apple": 2, "pear": 1}, "price": 250},
]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "promos.json"

    def tearDown(self):
        self.tmp.cleanup()

    def promos(self, rows=ROWS):
        self.path.write_text(json.dumps(rows))
        return load_promos(self.path)

    def cart(self, **lines):
        c = Cart()
        for sku, qty in lines.items():
            c.add(sku, qty)
        return c


class Promotions(Base):
    def test_load(self):
        p = self.promos()
        self.assertEqual([x.name for x in p], ["3 for 2 apples", "lunch"])
        for bad in [{"name": "x", "kind": "multibuy", "sku": "apple", "buy": 3, "pay": 3},
                    {"name": "x", "kind": "multibuy", "sku": "kiwi", "buy": 3, "pay": 2},
                    {"name": "x", "kind": "bundle", "items": {"apple": 1}, "price": 50},
                    {"name": "x", "kind": "sale"}]:
            with self.assertRaises(ShopError, msg=bad):
                self.promos([bad])
        with self.assertRaises(ShopError):
            self.promos([ROWS[0], dict(ROWS[1], name="3 for 2 apples")])

    def test_multibuy(self):
        self.assertEqual(pricing.promotions(self.cart(apple=7), self.promos()), (240, {"3 for 2 apples": 2}))

    def test_best_not_greedy(self):
        # one multibuy saves 120 and one lunch 85, but two lunches (170) beat a multibuy plus nothing (120)
        self.assertEqual(pricing.promotions(self.cart(apple=4, pear=2), self.promos()), (170, {"lunch": 2}))

    def test_mixed(self):
        # 3 for 2 (120) + 2 lunches (170) = 290 from apple 7, pear 2
        self.assertEqual(pricing.promotions(self.cart(apple=7, pear=2), self.promos()), (290, {"3 for 2 apples": 1, "lunch": 2}))

    def test_no_promos(self):
        self.assertEqual(pricing.promotions(self.cart(apple=7)), (0, {}))
        self.assertEqual(pricing.total(self.cart(apple=3), "0"), 360)

    def test_receipt(self):
        self.assertEqual(render(self.cart(apple=7, pear=2), "10", self.promos()).splitlines(), [
            "apple x7                  8.40",
            "pear x2                   1.90",
            "3 for 2 apples x1        -1.20",
            "lunch x2                 -1.70",
            "Subtotal                  7.40",
            "Tax                       0.74",
            "Total                     8.14"])

    def test_cli(self):
        self.promos()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["--promos", str(self.path), "apple=3"]), 0)
        self.assertEqual(out.getvalue().splitlines()[1:3], ["3 for 2 apples x1        -1.20", "Subtotal                  2.40"])
