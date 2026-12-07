import os, sqlite3, tempfile, unittest
from events import EventStore


class T(unittest.TestCase):
    def test_severity(self):
        s = EventStore(":memory:")
        s.add(1, "a")
        s.add(2, "b", "error")
        self.assertEqual([e["message"] for e in s.recent(min_severity="warning")], ["b"])
        self.assertEqual(s.counts(), {"info": 1, "warning": 0, "error": 1})

    def test_existing_database(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "old.db")
            db = sqlite3.connect(path)
            db.execute("CREATE TABLE events (id INTEGER PRIMARY KEY, ts REAL, message TEXT)")
            db.executemany("INSERT INTO events (ts, message) VALUES (?, ?)", [(5, "m"), (6, "n")])
            db.commit()
            db.close()
            for _ in range(2):
                s = EventStore(path)
                self.assertEqual(s.counts(), {"info": 2, "warning": 0, "error": 0})
                self.assertEqual({e["severity"] for e in s.recent()}, {"info"})
                s.close()

    def test_add_many_levels_limit(self):
        s = EventStore(":memory:")
        s.add_many([(10, "a", "error"), (11, "b"), (12, "c", "warning"), (13, "d", "info")])
        self.assertEqual([e["message"] for e in s.recent(min_severity="warning")], ["c", "a"])
        self.assertEqual([e["severity"] for e in s.recent(2)], ["info", "warning"])
        self.assertEqual(s.counts(), {"info": 2, "warning": 1, "error": 1})

    def test_unknown_severity_and_all_or_nothing(self):
        s = EventStore(":memory:")
        with self.assertRaises(ValueError):
            s.add(1, "x", "debug")
        with self.assertRaises(ValueError):
            s.add_many([(1, "a"), (2, "b", "error"), (3, "c", "nope")])
        s.add(4, "d")
        self.assertEqual(s.counts(), {"info": 1, "warning": 0, "error": 0})

    def test_purge(self):
        s = EventStore(":memory:")
        s.add_many([(2, "e", "error"), (2, "w", "warning"), (3, "i"), (3, "i2"), (50, "keep", "warning")])
        self.assertEqual(s.purge(10), 3)
        self.assertEqual(s.counts(), {"info": 0, "warning": 1, "error": 1})
