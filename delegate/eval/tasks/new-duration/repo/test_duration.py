import unittest
from duration import parse_duration, format_duration


class T(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_duration("1h30m"), 5400)
        self.assertEqual(parse_duration("45s"), 45)

    def test_format(self):
        self.assertEqual(format_duration(5400), "1h30m")

    def test_bad(self):
        with self.assertRaises(ValueError):
            parse_duration("")
