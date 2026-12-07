import unittest
from library import Library


class T(unittest.TestCase):
    def test_suspend(self):
        lib = Library()
        lib.add_book("i", "Dune", "Herbert")
        lib.add_member("a", "Ann")
        lib.suspend("a")
        with self.assertRaises(PermissionError):
            lib.checkout("i", "a", 1)
        lib.reinstate("a")
        self.assertEqual(lib.checkout("i", "a", 1), 15)
