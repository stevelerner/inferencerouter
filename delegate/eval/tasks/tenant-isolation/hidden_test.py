import unittest
from export import export
from service import Notes


class H(unittest.TestCase):
    def setUp(self):
        self.n = n = Notes()
        self.a = n.create("a", "alpha", "secret-a")
        self.b = n.create("b", "beta", "secret-b")

    def test_reads_after_warm_cache(self):
        n = self.n
        self.assertEqual(n.get("a", self.a), {"id": self.a, "title": "alpha", "body": "secret-a"})
        self.assertIsNone(n.get("b", self.a))
        self.assertEqual(n.titles("a"), ["alpha"])
        self.assertEqual(n.titles("b"), ["beta"])
        self.assertEqual((n.count("a"), n.count("b"), n.count("c")), (1, 1, 0))
        self.assertEqual(n.search("b", "secret"), [self.b])
        self.assertEqual(export(n, "a"), "alpha: secret-a")

    def test_foreign_get_does_not_poison_owner(self):
        self.assertIsNone(self.n.get("b", self.a))
        self.assertEqual(self.n.get("a", self.a)["body"], "secret-a")

    def test_foreign_writes(self):
        n = self.n
        n.get("a", self.a)
        for call in (lambda: n.edit("b", self.a, "x"), lambda: n.remove("b", self.a),
                     lambda: n.edit("a", 999, "x"), lambda: n.remove("a", 999)):
            with self.assertRaises(KeyError):
                call()
        self.assertEqual(n.get("a", self.a)["body"], "secret-a")
        self.assertEqual(n.count("a"), 1)

    def test_own_writes_refresh(self):
        n = self.n
        n.get("a", self.a), n.count("a"), n.titles("a")
        n.edit("a", self.a, "new")
        self.assertEqual(n.get("a", self.a)["body"], "new")
        n.remove("a", self.a)
        self.assertEqual((n.get("a", self.a), n.count("a"), n.titles("a")), (None, 0, []))
