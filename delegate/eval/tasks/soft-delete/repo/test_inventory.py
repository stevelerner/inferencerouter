import unittest
from inventory import Inventory


class T(unittest.TestCase):
    def test_delete(self):
        inv = Inventory()
        inv.add("a", "Apple", "fruit", 2, 10)
        inv.delete("a")
        self.assertNotIn("a", inv)
        self.assertEqual(inv.list_items(), [])
