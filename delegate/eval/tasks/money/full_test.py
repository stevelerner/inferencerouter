import unittest
from money import parse_amount, format_amount, split


class T(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(parse_amount("1,234.5"), 123450)
        self.assertEqual(format_amount(123450), "1,234.50")
        self.assertEqual(split(100, 3), [34, 33, 33])

    def test_parse(self):
        for text, cents in (("0", 0), ("0.3", 30), ("-2.01", -201), ("4500", 450000), ("7,000,001", 700000100),
                            ("-0.01", -1), ("70368744177665.99", 7036874417766599)):
            self.assertEqual(parse_amount(text), cents, text)

    def test_reject(self):
        for bad in ["", "007", "0,500", "12,34", "1234,567", "1,000,00", "3.001", ".25", "25.", "+1", "1 ", "\t1",
                    "1\n", "-0", "-0.0", "٢", "³", 12, 1.5, None]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_amount(bad)

    def test_format(self):
        self.assertEqual(format_amount(0), "0.00")
        self.assertEqual(format_amount(-7), "-0.07")
        self.assertEqual(format_amount(-100000000), "-1,000,000.00")
        for bad in (False, 2.5, "10"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                format_amount(bad)

    def test_split(self):
        self.assertEqual(split(-101, 2), [-51, -50])
        self.assertEqual(split(1, 3), [1, 0, 0])
        for bad in (0, -3, 1.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                split(5, bad)
