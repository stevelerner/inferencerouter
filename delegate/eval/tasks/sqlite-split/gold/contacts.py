import sqlite3

TABLE = ("CREATE TABLE {} (id INTEGER PRIMARY KEY, first TEXT NOT NULL, last TEXT NOT NULL, "
         "balance_cents INTEGER NOT NULL)")


class Contacts:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        columns = [r[1] for r in self.db.execute("PRAGMA table_info(contacts)")]
        if "name" in columns:
            self._migrate()
        self.db.execute("PRAGMA foreign_keys = ON")
        with self.db:
            self.db.execute(TABLE.format("IF NOT EXISTS contacts"))
            self.db.execute("CREATE TABLE IF NOT EXISTS notes (id INTEGER PRIMARY KEY, "
                            "contact_id INTEGER NOT NULL REFERENCES contacts(id) ON DELETE CASCADE, text TEXT NOT NULL)")

    def _migrate(self):
        rows = self.db.execute("SELECT id, name, balance FROM contacts").fetchall()
        self.db.execute("PRAGMA foreign_keys = OFF")
        with self.db:
            self.db.execute("BEGIN")
            self.db.execute(TABLE.format("contacts_new"))
            for contact_id, name, balance in rows:
                first, _, last = name.strip().partition(" ")
                self.db.execute("INSERT INTO contacts_new VALUES (?, ?, ?, ?)",
                                (contact_id, first, last.strip(), round((balance or 0) * 100)))
            self.db.execute("DROP TABLE contacts")
            self.db.execute("ALTER TABLE contacts_new RENAME TO contacts")

    def add(self, first, last, balance_cents=0):
        with self.db:
            return self.db.execute("INSERT INTO contacts (first, last, balance_cents) VALUES (?, ?, ?)",
                                   (first, last, balance_cents)).lastrowid

    def get(self, contact_id):
        row = self.db.execute("SELECT id, first, last, balance_cents FROM contacts WHERE id = ?",
                              (contact_id,)).fetchone()
        return dict(zip(("id", "first", "last", "balance_cents"), row)) if row else None

    def pay(self, contact_id, cents):
        if type(cents) is not int or cents <= 0:
            raise ValueError("cents must be a positive int")
        with self.db:
            done = self.db.execute("UPDATE contacts SET balance_cents = balance_cents + ? WHERE id = ?",
                                   (cents, contact_id))
        if not done.rowcount:
            raise KeyError(contact_id)

    def remove(self, contact_id):
        with self.db:
            done = self.db.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))
        if not done.rowcount:
            raise KeyError(contact_id)

    def add_note(self, contact_id, text):
        with self.db:
            self.db.execute("INSERT INTO notes (contact_id, text) VALUES (?, ?)", (contact_id, text))

    def notes(self, contact_id):
        rows = self.db.execute("SELECT text FROM notes WHERE contact_id = ? ORDER BY id", (contact_id,))
        return [r[0] for r in rows]

    def total_cents(self):
        return self.db.execute("SELECT SUM(balance_cents) FROM contacts").fetchone()[0] or 0

    def close(self):
        self.db.close()
