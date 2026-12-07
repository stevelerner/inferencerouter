import unittest
from booking import Calendar


class T(unittest.TestCase):
    def test_basic(self):
        c = Calendar(2)
        c.book(0, 10, 2)
        with self.assertRaises(ValueError):
            c.book(5, 6)
        self.assertEqual(c.first_slot(3), 10)
