import contextlib, datetime, io, json, tempfile, time, unittest
from pathlib import Path

from shop import pricing
from shop.cart import Cart, ShopError
from shop.catalog import PRICES
from shop.cli import main
from shop.codes import load_codes
from shop.promos import load_promos
from shop.receipt import render


class Hidden(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "promos.json"

    def tearDown(self):
        self.tmp.cleanup()

    def promos(self, rows):
        self.path.write_text(json.dumps(rows))
        return load_promos(self.path)

    def cart(self, **lines):
        c = Cart()
        for sku, qty in lines.items():
            c.add(sku, qty)
        return c

    def check_plan(self, lines, rows, saving):
        promos = self.promos(rows)
        got, applied = pricing.promotions(self.cart(**lines), promos)
        self.assertEqual(got, saving)
        by = {p["name"]: p for p in rows}
        used, total = {}, 0
        for name, times in applied.items():
            r = by[name]
            items = {r["sku"]: r["buy"]} if r["kind"] == "multibuy" else r["items"]
            price = PRICES[r["sku"]] * r["pay"] if r["kind"] == "multibuy" else r["price"]
            for s, q in items.items():
                used[s] = used.get(s, 0) + q * times
            total += (sum(PRICES[s] * q for s, q in items.items()) - price) * times
        self.assertTrue(all(used[s] <= lines.get(s, 0) for s in used), applied)
        self.assertEqual(total, saving)

    def test_losing_bundle_never_used(self):
        rows = [{"name": "dear", "kind": "bundle", "items": {"apple": 1, "pear": 1}, "price": 300},
                {"name": "even", "kind": "bundle", "items": {"apple": 1, "pear": 1}, "price": 215}]
        self.assertEqual(pricing.promotions(self.cart(apple=2, pear=2), self.promos(rows)), (0, {}))
        self.assertNotIn("dear", render(self.cart(apple=2, pear=2), "0", self.promos(rows)))

    def test_bundle_needing_missing_sku(self):
        rows = [{"name": "bowl", "kind": "bundle", "items": {"apple": 2, "melon": 1}, "price": 500}]
        self.assertEqual(pricing.promotions(self.cart(apple=5), self.promos(rows)), (0, {}))

    def test_harder_optimum(self):
        rows = [{"name": "A", "kind": "multibuy", "sku": "melon", "buy": 2, "pay": 1},
                {"name": "B", "kind": "bundle", "items": {"melon": 1, "grapes": 1}, "price": 500},
                {"name": "C", "kind": "bundle", "items": {"grapes": 2, "apple": 1}, "price": 600},
                {"name": "D", "kind": "multibuy", "sku": "grapes", "buy": 4, "pay": 3}]
        self.check_plan({"melon": 3, "grapes": 5, "apple": 2}, rows, 1435)
        self.check_plan({"melon": 1, "grapes": 4, "apple": 1}, rows, 667)

    def test_ties_give_a_valid_plan(self):
        rows = [{"name": "X", "kind": "bundle", "items": {"apple": 1, "pear": 1}, "price": 115},
                {"name": "Y", "kind": "bundle", "items": {"apple": 1, "pear": 1}, "price": 115}]
        self.check_plan({"apple": 3, "pear": 2}, rows, 200)

    def test_large_cart_is_fast(self):
        rows = [{"name": "a3", "kind": "multibuy", "sku": "apple", "buy": 3, "pay": 2},
                {"name": "p5", "kind": "multibuy", "sku": "pear", "buy": 5, "pay": 3},
                {"name": "ap", "kind": "bundle", "items": {"apple": 2, "pear": 1}, "price": 250},
                {"name": "mg", "kind": "bundle", "items": {"melon": 1, "grapes": 1, "apple": 1}, "price": 800},
                {"name": "g2", "kind": "multibuy", "sku": "grapes", "buy": 2, "pay": 1}]
        started = time.time()
        got, _ = pricing.promotions(self.cart(apple=40, pear=40, melon=10, grapes=25), self.promos(rows))
        self.assertLess(time.time() - started, 20)
        self.check_plan({"apple": 40, "pear": 40, "melon": 10, "grapes": 25}, rows, got)
        self.assertEqual(got, 8037)

    def test_code_applies_after_promotions(self):
        promos = self.promos([{"name": "3 for 2 apples", "kind": "multibuy", "sku": "apple", "buy": 3, "pay": 2}])
        codes_path = Path(self.tmp.name) / "codes.json"
        codes_path.write_text(json.dumps([{"code": "FIVE", "kind": "fixed", "value": 100, "min_subtotal": 300},
                                          {"code": "TEN", "kind": "percent", "value": 10}]))
        codes = load_codes(codes_path)
        c = self.cart(apple=3)                                  # 360 list, 240 after the promotion: below 300
        c.apply_code("FIVE", codes, datetime.date(2026, 1, 1))
        self.assertEqual(pricing.discount(c, promos), 0)
        self.assertEqual(pricing.total(c, "0", promos), 240)
        c = self.cart(apple=6)
        c.apply_code("TEN", codes, datetime.date(2026, 1, 1))
        self.assertEqual(pricing.discount(c, promos), 48)
        self.assertEqual(render(c, "0", promos).splitlines()[-4:], [
            "Subtotal                  4.80", "Discount TEN             -0.48", "Tax                       0.00",
            "Total                     4.32"])

    def test_more_bad_files(self):
        for bad in [{"name": "x", "kind": "multibuy", "sku": "apple", "buy": 1, "pay": 0},
                    {"name": "x", "kind": "multibuy", "sku": "apple", "buy": True, "pay": 1},
                    {"name": "x", "kind": "multibuy", "sku": "apple", "buy": 3, "pay": 0},
                    {"name": "x", "kind": "bundle", "items": {"apple": 1, "kiwi": 1}, "price": 50},
                    {"name": "x", "kind": "bundle", "items": {"apple": 2}, "price": -1},
                    {"name": "x", "kind": "bundle", "items": {"apple": 0, "pear": 2}, "price": 50},
                    {"name": "", "kind": "bundle", "items": {"apple": 2}, "price": 50},
                    {"kind": "bundle", "items": {"apple": 2}, "price": 50}]:
            with self.assertRaises(ShopError, msg=bad):
                self.promos([bad])

    def test_cli_without_promos_unchanged(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(main(["apple=3"]), 0)
        self.assertEqual(out.getvalue().splitlines(), ["apple x3                  3.60", "Subtotal                  3.60",
                                                        "Tax                       0.00", "Total                     3.60"])
        self.assertEqual(render(self.cart(apple=3), "0", []), render(self.cart(apple=3), "0"))
