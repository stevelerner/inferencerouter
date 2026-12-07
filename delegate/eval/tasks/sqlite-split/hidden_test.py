import os, sqlite3, tempfile, unittest
from contacts import Contacts


def old_database(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE contacts (id INTEGER PRIMARY KEY, name TEXT NOT NULL, balance REAL)")
    db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, "
               "contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE, text TEXT NOT NULL)")
    db.executemany("INSERT INTO contacts VALUES (?, ?, ?)",
                   [(3, "Grace Brewster Hopper", 0.29), (7, "  Plato ", None), (9, "Alan  Turing", 19.99)])
    db.executemany("INSERT INTO notes (contact_id, text) VALUES (?, ?)", [(3, "n1"), (3, "n2"), (9, "n3")])
    db.commit()
    db.close()


class H(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "c.db")

    def open(self):
        c = Contacts(self.path)
        self.addCleanup(c.close)
        return c

    def test_data(self):
        old_database(self.path)
        self.open().close()
        c = self.open()
        self.assertEqual(c.get(3), {"id": 3, "first": "Grace", "last": "Brewster Hopper", "balance_cents": 29})
        self.assertEqual(c.get(7), {"id": 7, "first": "Plato", "last": "", "balance_cents": 0})
        self.assertEqual(c.get(9), {"id": 9, "first": "Alan", "last": "Turing", "balance_cents": 1999})
        self.assertEqual((c.notes(3), c.notes(9), c.total_cents()), (["n1", "n2"], ["n3"], 2028))

    def test_schema_and_cascade(self):
        old_database(self.path)
        c = self.open()
        c.remove(3)
        self.assertEqual((c.notes(3), c.notes(9)), ([], ["n3"]))
        new = c.add("New", "Person")
        c.add_note(new, "hi")
        c.close()
        db = sqlite3.connect(self.path)
        info = {r[1]: r[3] for r in db.execute("PRAGMA table_info(contacts)")}
        db.close()
        self.assertEqual(set(info), {"id", "first", "last", "balance_cents"})
        self.assertTrue(info["first"] and info["last"] and info["balance_cents"])
        c = self.open()
        c.remove(new)
        self.assertEqual(c.notes(new), [])

    def test_api(self):
        c = self.open()
        self.assertEqual(c.total_cents(), 0)
        a = c.add("A", "B")
        self.assertIsNone(c.get(a + 1))
        for bad in (0, -5, 1.5, "5"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                c.pay(a, bad)
        for call in (lambda: c.pay(99, 1), lambda: c.remove(99)):
            with self.assertRaises(KeyError):
                call()
        self.assertEqual(c.get(a)["balance_cents"], 0)
