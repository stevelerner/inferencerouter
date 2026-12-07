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


class Codes(Base):
    def test_load_codes_keyed_by_upper_case(self):
        from shop.codes import Code
        codes = self.codes()
        self.assertEqual(sorted(codes), ["FIVE", "OLD", "TEN"])
        self.assertEqual(codes["FIVE"], Code("FIVE", "fixed", 500, 2000, None))
        self.assertEqual(codes["OLD"].expires, D(2026, 1, 31))
        self.assertEqual(codes["TEN"].min_subtotal, 0)

    def test_bad_codes_refused(self):
        from shop.codes import load_codes
        for row in [{"code": "A", "kind": "percent", "value": 0}, {"code": "A", "kind": "percent", "value": 101},
                    {"code": "A", "kind": "fixed", "value": 0}, {"code": "A", "kind": "bogo", "value": 1},
                    {"code": "A", "kind": "fixed", "value": 2.5}]:
            with self.subTest(row=row), self.assertRaises(ShopError):
                load_codes(self.write_codes([row]))
        with self.assertRaises(ShopError):
            load_codes(self.write_codes([{"code": "a", "kind": "fixed", "value": 1}, {"code": "A", "kind": "fixed", "value": 2}]))
