from cache import Cache
from db import DB


class Notes:
    def __init__(self, db=None, cache=None):
        self.db = db or DB()
        self.cache = cache or Cache()

    def create(self, title, body):
        note_id = self.db.insert(title, body)
        self.cache.drop("list", "count")
        return note_id

    def get(self, note_id):
        return self.cache.get_or(f"note:{note_id}", lambda: self.db.fetch(note_id))

    def titles(self):
        return self.cache.get_or("list", lambda: [r["title"] for r in self.db.all()])

    def count(self):
        return self.cache.get_or("count", lambda: len(self.db.all()))

    def search(self, text):
        return [r["id"] for r in self.db.all() if text in r["body"] or text in r["title"]]

    def edit(self, note_id, body):
        self.db.update(note_id, body)
        self.cache.drop(f"note:{note_id}")

    def remove(self, note_id):
        self.db.delete(note_id)
        self.cache.drop(f"note:{note_id}", "list", "count")
