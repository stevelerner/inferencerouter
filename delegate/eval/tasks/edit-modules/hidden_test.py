import unittest
from store import Store
from service import record
from report import totals


class H(unittest.TestCase):
    def test_validation(self):
        s = Store()
        for bad in ["usd", "US", "USDX", "USD\n", "\u00c9UR", ""]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                record(s, "a", 1, bad)
        with self.assertRaises(ValueError):
            record(s, "a", 0, "USD")
        self.assertEqual(s.rows(), [])

    def test_filter_and_default(self):
        s = Store()
        s.add("a", 2)
        record(s, "b", 3, "GBP")
        record(s, "b", 4, "GBP")
        self.assertEqual(totals(s), {"a": {"USD": 2}, "b": {"GBP": 7}})
        self.assertEqual(totals(s, currency="GBP"), {"b": 7})
        self.assertEqual(totals(s, currency="JPY"), {})
