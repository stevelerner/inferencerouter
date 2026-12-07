import os, sqlite3, tempfile, unittest
from contacts import Contacts


class T(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "old.db")
        db = sqlite3.connect(self.path)
        db.execute("CREATE TABLE contacts (id INTEGER PRIMARY KEY, name TEXT NOT NULL, balance REAL)")
        db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, "
                   "contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE, text TEXT NOT NULL)")
        db.executemany("INSERT INTO contacts VALUES (?, ?, ?)",
                       [(2, " Mary Ann Evans ", 1.15), (5, "Cher", None), (6, "Kurt   Godel", 2.675000001)])
        db.executemany("INSERT INTO notes (contact_id, text) VALUES (?, ?)", [(2, "a"), (5, "b")])
        db.commit()
        db.close()

    def open(self, path=None):
        c = Contacts(path or self.path)
        self.addCleanup(c.close)
        return c

    def test_new(self):
        c = self.open(":memory:")
        self.assertEqual(c.total_cents(), 0)
        a = c.add("Ada", "Byron", 150)
        c.pay(a, 50)
        self.assertEqual(c.get(a), {"id": a, "first": "Ada", "last": "Byron", "balance_cents": 200})
        self.assertEqual(c.total_cents(), 200)
        self.assertIsNone(c.get(a + 5))

    def test_migrate_data_and_reopen(self):
        self.open().close()
        c = self.open()
        self.assertEqual(c.get(2), {"id": 2, "first": "Mary", "last": "Ann Evans", "balance_cents": 115})
        self.assertEqual(c.get(5), {"id": 5, "first": "Cher", "last": "", "balance_cents": 0})
        self.assertEqual(c.get(6), {"id": 6, "first": "Kurt", "last": "Godel", "balance_cents": 268})
        self.assertEqual((c.notes(2), c.notes(5)), (["a"], ["b"]))

    def test_schema_and_cascade(self):
        c = self.open()
        c.remove(2)
        self.assertEqual((c.notes(2), c.notes(5)), ([], ["b"]))
        c.close()
        db = sqlite3.connect(self.path)
        info = {r[1]: r[3] for r in db.execute("PRAGMA table_info(contacts)")}
        db.close()
        self.assertEqual(set(info), {"id", "first", "last", "balance_cents"})
        self.assertTrue(info["first"] and info["last"] and info["balance_cents"])

    def test_errors(self):
        c = self.open()
        for bad in (0, -1, 2.0, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                c.pay(2, bad)
        for call in (lambda: c.pay(404, 10), lambda: c.remove(404)):
            with self.assertRaises(KeyError):
                call()
