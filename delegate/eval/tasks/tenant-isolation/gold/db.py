class DB:
    def __init__(self):
        self.rows = {}
        self.next_id = 1

    def insert(self, tenant, title, body):
        note_id, self.next_id = self.next_id, self.next_id + 1
        self.rows[note_id] = {"id": note_id, "tenant": tenant, "title": title, "body": body}
        return note_id

    def fetch(self, note_id):
        row = self.rows.get(note_id)
        return dict(row) if row else None

    def all(self, tenant):
        return [dict(r) for r in self.rows.values() if r["tenant"] == tenant]

    def owned(self, tenant, note_id):
        if self.rows.get(note_id, {}).get("tenant") != tenant:
            raise KeyError(note_id)

    def update(self, note_id, body):
        self.rows[note_id]["body"] = body

    def delete(self, note_id):
        del self.rows[note_id]
