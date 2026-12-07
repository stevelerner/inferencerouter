import sqlite3


class Contacts:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys = ON")
        with self.db:
            self.db.execute("CREATE TABLE IF NOT EXISTS contacts "
                            "(id INTEGER PRIMARY KEY, name TEXT NOT NULL, balance REAL)")
            self.db.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, "
                            "contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE, text TEXT NOT NULL)")

    def add(self, name, balance=0.0):
        with self.db:
            return self.db.execute("INSERT INTO contacts (name, balance) VALUES (?, ?)", (name, balance)).lastrowid

    def get(self, contact_id):
        row = self.db.execute("SELECT id, name, balance FROM contacts WHERE id = ?", (contact_id,)).fetchone()
        return dict(zip(("id", "name", "balance"), row)) if row else None

    def pay(self, contact_id, amount):
        with self.db:
            self.db.execute("UPDATE contacts SET balance = balance + ? WHERE id = ?", (amount, contact_id))

    def remove(self, contact_id):
        with self.db:
            self.db.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))

    def add_note(self, contact_id, text):
        with self.db:
            self.db.execute("INSERT INTO notes (contact_id, text) VALUES (?, ?)", (contact_id, text))

    def notes(self, contact_id):
        rows = self.db.execute("SELECT text FROM notes WHERE contact_id = ? ORDER BY id", (contact_id,))
        return [r[0] for r in rows]

    def total(self):
        return self.db.execute("SELECT SUM(balance) FROM contacts").fetchone()[0] or 0.0

    def close(self):
        self.db.close()
