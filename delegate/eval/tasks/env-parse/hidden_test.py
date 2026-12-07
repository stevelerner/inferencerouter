import unittest
from envfile import parse_env


class H(unittest.TestCase):
    def test_ok(self):
        self.assertEqual(parse_env('  # x\r\n\t\r\n_K9=a=b#c\r\nE=\r\nQ="a\\"b\\\\n\\nz # no"\r\nW=""'),
                         {"_K9": "a=b#c", "E": "", "Q": 'a"b\\n\nz # no', "W": ""})
        self.assertEqual(parse_env(""), {})
        self.assertEqual(parse_env("U=a b"), {"U": "a b"})

    def test_bad(self):
        for bad in [" A=1", "A =1", "A= 1", "A=1 ", "a=1", "9A=1", "É=1", "A", "=1", "export A=1", 'A=x"y',
                    'A="x', 'A="x"y', 'A="x" ', 'A="x\\t"', 'A="x\\"', 'A="a"b"', "A=1\tB"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_env(bad)

    def test_line_number(self):
        for text in ("# a\n\nA=1\nA=2", "# a\n\nB=1\n b=2"):
            with self.assertRaisesRegex(ValueError, r"line 4(?!\d)"):
                parse_env(text)
