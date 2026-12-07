import unittest
from inventory import Inventory


class T(unittest.TestCase):
    def setUp(self):
        self.inv = inv = Inventory()
        inv.add("x", "Xylophone", "music", 9, 7)
        inv.add("y", "Yarn", "craft", 2, 5)
        inv.reserve("x", 2)
        inv.total_value(), inv.categories(), inv.by_category(), inv.most_valuable(), inv.list_items()
        inv.delete("x")

    def test_delete(self):
        self.assertNotIn("x", self.inv)
        self.assertEqual(len(self.inv.list_items()), 1)

    def test_readers(self):
        inv = self.inv
        self.assertEqual(len(inv), 1)
        self.assertEqual(inv.search("xylo"), [])
        self.assertEqual(inv.total_value(), 10)
        self.assertEqual(inv.low_stock(1000), ["y"])
        self.assertEqual(inv.categories(), ["craft"])
        self.assertEqual(inv.by_category(), {"craft": ["y"]})
        self.assertEqual(inv.most_valuable(), ["y"])
        self.assertEqual(inv.reserved_total(), 0)
        self.assertNotIn("Xylophone", inv.export_csv())

    def test_writers(self):
        inv = self.inv
        for call in (lambda: inv.get("x"), lambda: inv.available("x"), lambda: inv.restock("x", 2),
                     lambda: inv.reserve("x", 2), lambda: inv.release("x", 2), lambda: inv.reprice("x", 4),
                     lambda: inv.rename("x", "q"), lambda: inv.delete("x"), lambda: inv.delete("nope")):
            with self.assertRaises(KeyError):
                call()
        self.assertEqual(inv.reprice_category("music", 3), 0)

    def test_history_and_re_add(self):
        inv = self.inv
        self.assertEqual(inv.history("x"), [("add", 7), ("reserve", 2), ("delete", 0)])
        inv.add("x", "Xebec", "boats", 1, 2)
        self.assertEqual(inv.get("x")["reserved"], 0)
        self.assertEqual(inv.total_value(), 12)
        self.assertEqual(inv.history("x")[:3], [("add", 7), ("reserve", 2), ("delete", 0)])
        self.assertEqual(len(inv.history("x")), 4)
