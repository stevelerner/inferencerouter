import os, sqlite3, tempfile, unittest
from events import EventStore


class H(unittest.TestCase):
    def test_old_database(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "e.db")
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, ts REAL, message TEXT)")
            db.execute("INSERT INTO events (ts, message) VALUES (1, 'old')")
            db.commit()
            db.close()
            s = EventStore(path)
            self.assertEqual(s.recent(), [{"id": 1, "ts": 1.0, "message": "old", "severity": "info"}])
            self.assertEqual(s.counts()["info"], 1)
            s.add(2, "new", "warning")
            s.close()
            s = EventStore(path)
            self.assertEqual(len(s.recent()), 2)
            s.close()

    def test_levels_and_limit(self):
        s = EventStore(":memory:")
        s.add_many([(1, "w", "warning"), (2, "e", "error"), (3, "i"), (4, "i2", "info")])
        self.assertEqual([e["message"] for e in s.recent(min_severity="warning")], ["e", "w"])
        self.assertEqual([e["message"] for e in s.recent(1, "warning")], ["e"])
        self.assertEqual([e["message"] for e in s.recent(min_severity="error")], ["e"])
        self.assertEqual(len(s.recent()), 4)

    def test_all_or_nothing(self):
        s = EventStore(":memory:")
        with self.assertRaises(ValueError):
            s.add_many([(1, "ok"), (2, "bad", "fatal")])
        s.add(3, "later")
        self.assertEqual([e["message"] for e in s.recent()], ["later"])
        with self.assertRaises(ValueError):
            s.add(1, "x", "ERROR")

    def test_purge(self):
        s = EventStore(":memory:")
        s.add_many([(1, "i"), (1, "e", "error"), (1, "w", "warning"), (9, "n")])
        self.assertEqual(s.purge(5), 2)
        self.assertEqual(s.counts(), {"info": 1, "warning": 0, "error": 1})
