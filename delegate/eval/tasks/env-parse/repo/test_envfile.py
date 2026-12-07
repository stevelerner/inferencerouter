import unittest
from envfile import parse_env


class T(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(parse_env('# c\nA=1\n\nB="two words"\n'), {"A": "1", "B": "two words"})

    def test_bad(self):
        with self.assertRaises(ValueError):
            parse_env("nonsense")
