import unittest
from duration import parse_duration, format_duration


class T(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(parse_duration("1h30m"), 5400)
        self.assertEqual(parse_duration("45s"), 45)
        self.assertEqual(parse_duration("2d5s"), 172805)
        self.assertEqual(parse_duration("3d4h5m6s"), 273906)
        self.assertEqual(parse_duration("100h"), 360000)

    def test_format(self):
        self.assertEqual(format_duration(5400), "1h30m")
        self.assertEqual(format_duration(0), "0s")
        self.assertEqual(format_duration(7), "7s")
        self.assertEqual(format_duration(172805), "2d5s")

    def test_bad(self):
        for bad in ["", "5s2m", "2m2m", "\t3m", "3m  ", "3m\n", "3m\r\n", "2h\t4s", "2h 4s", "+3m", "-3m", "2.5m",
                    "3", "m", "3w", "3M", "３m", "²m", "3m4"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_duration(bad)

    def test_negative(self):
        with self.assertRaises(ValueError):
            format_duration(-60)
