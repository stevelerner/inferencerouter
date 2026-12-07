import unittest
from contacts import Contacts


class T(unittest.TestCase):
    def test_new(self):
        c = Contacts(":memory:")
        a = c.add("Ada", "Byron", 150)
        c.pay(a, 50)
        self.assertEqual(c.get(a), {"id": a, "first": "Ada", "last": "Byron", "balance_cents": 200})
        self.assertEqual(c.total_cents(), 200)
