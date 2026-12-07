import unittest
from inventory import Inventory


class H(unittest.TestCase):
    def setUp(self):
        self.inv = inv = Inventory()
        inv.add("a", "Apple", "fruit", 2, 10)
        inv.add("b", "Bolt", "hardware", 1, 3)
        inv.reserve("a", 4)
        self.assertEqual(inv.total_value(), 23)
        inv.delete("a")

    def test_readers(self):
        inv = self.inv
        self.assertEqual(len(inv), 1)
        self.assertEqual(inv.search("app"), [])
        self.assertEqual(inv.total_value(), 3)
        self.assertEqual(inv.low_stock(100), ["b"])
        self.assertEqual(inv.categories(), ["hardware"])
        self.assertEqual(inv.by_category(), {"hardware": ["b"]})
        self.assertEqual(inv.most_valuable(), ["b"])
        self.assertEqual(inv.reserved_total(), 0)
        self.assertNotIn("Apple", inv.export_csv())

    def test_writers(self):
        inv = self.inv
        for call in (lambda: inv.get("a"), lambda: inv.available("a"), lambda: inv.restock("a", 1),
                     lambda: inv.reserve("a", 1), lambda: inv.release("a", 1), lambda: inv.reprice("a", 3),
                     lambda: inv.rename("a", "x"), lambda: inv.delete("a"), lambda: inv.delete("zz")):
            with self.assertRaises(KeyError):
                call()
        self.assertEqual(inv.reprice_category("fruit", 2), 0)

    def test_history_and_re_add(self):
        inv = self.inv
        self.assertEqual(inv.history("a"), [("add", 10), ("reserve", 4), ("delete", 0)])
        inv.add("a", "Avocado", "fruit", 5, 1)
        self.assertEqual(inv.get("a")["reserved"], 0)
        self.assertEqual(inv.total_value(), 8)
        self.assertEqual(len(inv.history("a")), 4)
