class DB:
    def __init__(self):
        self.rows = {}
        self.next_id = 1

    def insert(self, title, body):
        note_id, self.next_id = self.next_id, self.next_id + 1
        self.rows[note_id] = {"id": note_id, "title": title, "body": body}
        return note_id

    def fetch(self, note_id):
        row = self.rows.get(note_id)
        return dict(row) if row else None

    def all(self):
        return [dict(r) for r in self.rows.values()]

    def update(self, note_id, body):
        self.rows[note_id]["body"] = body

    def delete(self, note_id):
        del self.rows[note_id]
