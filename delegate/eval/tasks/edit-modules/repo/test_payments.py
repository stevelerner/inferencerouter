import unittest
from store import Store
from service import record
from report import totals


class T(unittest.TestCase):
    def test_totals(self):
        s = Store()
        record(s, "ann", 5)
        record(s, "ann", 7, "EUR")
        self.assertEqual(totals(s), {"ann": {"USD": 5, "EUR": 7}})
        self.assertEqual(totals(s, currency="EUR"), {"ann": 7})
