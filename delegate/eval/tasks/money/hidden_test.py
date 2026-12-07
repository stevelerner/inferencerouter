import unittest
from money import parse_amount, format_amount, split


class H(unittest.TestCase):
    def test_parse(self):
        for text, cents in (("0", 0), ("0.07", 7), ("-0.5", -50), ("1000000", 100000000),
                            ("12,000,000.99", 1200000099), ("90071992547409.93", 9007199254740993)):
            self.assertEqual(parse_amount(text), cents, text)

    def test_reject(self):
        for bad in ["", "-", "05", "00", "0,001", "01,000", "1,00", "1,0000", "1000,000", ",100", "1,,000", "1.234",
                    ".5", "5.", "+5", " 5", "5\n", "--5", "-0", "-0.00", "1e3", "５", "1.٥", 5, None, b"5"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_amount(bad)

    def test_format(self):
        for cents, text in ((0, "0.00"), (5, "0.05"), (-5, "-0.05"), (-123405, "-1,234.05"),
                            (9007199254740993, "90,071,992,547,409.93")):
            self.assertEqual(format_amount(cents), text)
        for bad in (True, 1.0, "1", None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                format_amount(bad)

    def test_split(self):
        self.assertEqual(split(-10, 3), [-4, -3, -3])
        self.assertEqual(split(2, 4), [1, 1, 0, 0])
        self.assertEqual(split(0, 2), [0, 0])
        for bad in (0, -1, 2.0, "2"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                split(10, bad)
