import unittest
from duration import parse_duration, format_duration


class H(unittest.TestCase):
    def test_all_units(self):
        self.assertEqual(parse_duration("1d2h3m4s"), 93784)
        self.assertEqual(format_duration(93784), "1d2h3m4s")
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(86400), "1d")
        self.assertEqual(parse_duration("90m"), 5400)

    def test_rejects(self):
        for bad in ["1m1h", "1h1h", " 1h", "1h ", "1h\n", "1h 2m", "-1h", "1.5h", "1x", "h", "\u0661h", "1H"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_duration(bad)

    def test_negative(self):
        with self.assertRaises(ValueError):
            format_duration(-1)
