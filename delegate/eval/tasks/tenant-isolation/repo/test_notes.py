import unittest
from service import Notes


class T(unittest.TestCase):
    def test_separate(self):
        n = Notes()
        a = n.create("acme", "t", "b")
        self.assertEqual(n.titles("other"), [])
        self.assertIsNone(n.get("other", a))
        self.assertEqual(n.get("acme", a), {"id": a, "title": "t", "body": "b"})
