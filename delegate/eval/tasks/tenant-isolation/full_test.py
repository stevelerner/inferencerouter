import unittest
from export import export
from service import Notes


class T(unittest.TestCase):
    def test_separate(self):
        n = Notes()
        a = n.create("acme", "t", "b")
        self.assertEqual(n.titles("other"), [])
        self.assertIsNone(n.get("other", a))
        self.assertEqual(n.get("acme", a), {"id": a, "title": "t", "body": "b"})

    def test_every_read(self):
        n = Notes()
        x = n.create("x", "plan", "launch")
        y = n.create("y", "memo", "lunch")
        self.assertIsNone(n.get("y", x))
        self.assertIsNone(n.get("x", 12345))
        self.assertEqual(n.get("x", x)["body"], "launch")
        self.assertEqual((n.titles("x"), n.titles("y")), (["plan"], ["memo"]))
        self.assertEqual((n.count("x"), n.count("y"), n.count("z")), (1, 1, 0))
        self.assertEqual(n.search("y", "l"), [y])
        self.assertEqual(export(n, "y"), "memo: lunch")

    def test_foreign_writes_change_nothing(self):
        n = Notes()
        x = n.create("x", "plan", "launch")
        n.get("x", x)
        for call in (lambda: n.edit("y", x, "hack"), lambda: n.remove("y", x),
                     lambda: n.edit("x", 4321, "hack"), lambda: n.remove("x", 4321)):
            with self.assertRaises(KeyError):
                call()
        self.assertEqual((n.get("x", x)["body"], n.count("x"), n.titles("x")), ("launch", 1, ["plan"]))

    def test_own_writes_visible(self):
        n = Notes()
        x = n.create("x", "plan", "launch")
        n.get("x", x), n.count("x"), n.titles("x")
        n.create("x", "two", "2")
        self.assertEqual((n.count("x"), n.titles("x")), (2, ["plan", "two"]))
        n.edit("x", x, "later")
        self.assertEqual(n.get("x", x)["body"], "later")
        n.remove("x", x)
        self.assertEqual((n.get("x", x), n.count("x"), n.titles("x")), (None, 1, ["two"]))
