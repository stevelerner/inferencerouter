import sqlite3

LEVELS = ("info", "warning", "error")


class EventStore:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY, ts REAL, message TEXT)")
        if "severity" not in [r[1] for r in self.db.execute("PRAGMA table_info(events)")]:
            self.db.execute("ALTER TABLE events ADD COLUMN severity TEXT NOT NULL DEFAULT 'info'")
        self.db.commit()

    def _insert(self, ts, message, severity="info"):
        if severity not in LEVELS:
            raise ValueError(f"bad severity: {severity!r}")
        return self.db.execute("INSERT INTO events (ts, message, severity) VALUES (?, ?, ?)",
                               (ts, message, severity)).lastrowid

    def add(self, ts, message, severity="info"):
        with self.db:
            return self._insert(ts, message, severity)

    def add_many(self, events):
        with self.db:
            for event in events:
                self._insert(*event)

    def recent(self, limit=10, min_severity="info"):
        wanted = LEVELS[LEVELS.index(min_severity):]
        marks = ",".join("?" * len(wanted))
        rows = self.db.execute(f"SELECT id, ts, message, severity FROM events WHERE severity IN ({marks}) "
                               "ORDER BY ts DESC, id DESC LIMIT ?", (*wanted, limit))
        return [{"id": i, "ts": t, "message": m, "severity": s} for i, t, m, s in rows]

    def counts(self):
        found = dict(self.db.execute("SELECT severity, COUNT(*) FROM events GROUP BY severity"))
        return {level: found.get(level, 0) for level in LEVELS}

    def purge(self, before):
        with self.db:
            return self.db.execute("DELETE FROM events WHERE ts < ? AND severity != 'error'", (before,)).rowcount

    def close(self):
        self.db.close()
