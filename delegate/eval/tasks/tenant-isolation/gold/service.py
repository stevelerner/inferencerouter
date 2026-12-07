from cache import Cache
from db import DB


class Notes:
    def __init__(self, db=None, cache=None):
        self.db = db or DB()
        self.cache = cache or Cache()

    def create(self, tenant, title, body):
        note_id = self.db.insert(tenant, title, body)
        self.cache.drop(("list", tenant), ("count", tenant), ("note", tenant, note_id))
        return note_id

    def get(self, tenant, note_id):
        def load():
            row = self.db.fetch(note_id)
            if not row or row.pop("tenant") != tenant:
                return None
            return row
        return self.cache.get_or(("note", tenant, note_id), load)

    def titles(self, tenant):
        return self.cache.get_or(("list", tenant), lambda: [r["title"] for r in self.db.all(tenant)])

    def count(self, tenant):
        return self.cache.get_or(("count", tenant), lambda: len(self.db.all(tenant)))

    def search(self, tenant, text):
        return [r["id"] for r in self.db.all(tenant) if text in r["body"] or text in r["title"]]

    def edit(self, tenant, note_id, body):
        self.db.owned(tenant, note_id)
        self.db.update(note_id, body)
        self.cache.drop(("note", tenant, note_id))

    def remove(self, tenant, note_id):
        self.db.owned(tenant, note_id)
        self.db.delete(note_id)
        self.cache.drop(("note", tenant, note_id), ("list", tenant), ("count", tenant))
