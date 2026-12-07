import unittest
from envfile import parse_env


class T(unittest.TestCase):
    def test_basic(self):
        self.assertEqual(parse_env('# c\nA=1\n\nB="two words"\n'), {"A": "1", "B": "two words"})

    def test_ignored_and_crlf(self):
        self.assertEqual(parse_env("\t # note\r\n   \r\nX_1=y\r\n_Z=\r\n"), {"X_1": "y", "_Z": ""})

    def test_values(self):
        self.assertEqual(parse_env("URL=h?a=1&b=#2"), {"URL": "h?a=1&b=#2"})
        self.assertEqual(parse_env('M="p\\nq \\\\ \\"r\\" #s"'), {"M": 'p\nq \\ "r" #s'})

    def test_bad(self):
        for bad in ["nonsense", "  K=v", "K = v", "K=v w", "K=v\t", "key=1", "1K=2", 'K=ab"', 'K="ab', 'K="ab"c',
                    'K="ab" #c', 'K="a\\x"', 'K="a"b"c"', "Δ=1"]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                parse_env(bad)

    def test_repeat_and_line_number(self):
        with self.assertRaisesRegex(ValueError, r"line 3(?!\d)"):
            parse_env("K=1\n#\nK=2")
