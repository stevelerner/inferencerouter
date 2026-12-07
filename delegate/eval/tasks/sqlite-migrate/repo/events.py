import sqlite3


class EventStore:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, ts REAL, message TEXT)")
        self.db.commit()

    def add(self, ts, message):
        cur = self.db.execute("INSERT INTO events (ts, message) VALUES (?, ?)", (ts, message))
        self.db.commit()
        return cur.lastrowid

    def add_many(self, events):
        for event in events:
            self.add(*event)

    def recent(self, limit=10):
        rows = self.db.execute("SELECT id, ts, message FROM events ORDER BY ts DESC, id DESC LIMIT ?", (limit,))
        return [{"id": i, "ts": t, "message": m} for i, t, m in rows]

    def purge(self, before):
        cur = self.db.execute("DELETE FROM events WHERE ts < ?", (before,))
        self.db.commit()
        return cur.rowcount

    def close(self):
        self.db.close()
