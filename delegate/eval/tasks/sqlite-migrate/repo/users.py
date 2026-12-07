import sqlite3


def open_users(path):
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, name TEXT)")
    columns = [row[1] for row in db.execute("PRAGMA table_info(users)")]
    if "email" not in columns:
        db.execute("ALTER TABLE users ADD COLUMN email TEXT NOT NULL DEFAULT ''")
    db.commit()
    return db
