import unittest
from money import parse_amount, format_amount, split


class T(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(parse_amount("1,234.5"), 123450)
        self.assertEqual(format_amount(123450), "1,234.50")
        self.assertEqual(split(100, 3), [34, 33, 33])
