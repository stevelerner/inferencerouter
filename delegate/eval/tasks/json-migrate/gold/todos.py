import json
import os
import tempfile

STATUSES = ("open", "doing", "done")


class TodoStore:
    def __init__(self, path):
        self.path = path
        self._items = {}
        self._next = 1
        if not os.path.exists(path):
            return
        with open(path) as f:
            data = json.load(f)
        if isinstance(data, list):
            for number, old in enumerate(data, 1):
                self._items[number] = {"id": number, "title": old["title"], "status": "done" if old["done"] else "open"}
            self._next = len(data) + 1
        elif data.get("version") == 2:
            self._items = {item["id"]: item for item in data["items"]}
            self._next = data["next_id"]
        else:
            raise ValueError("unknown version")

    def _save(self, items, next_id):
        data = {"version": 2, "next_id": next_id, "items": [items[i] for i in sorted(items)]}
        fd, temp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(self.path)))
        try:
            with os.fdopen(fd, "w") as f:
                json.dump(data, f)
            os.replace(temp, self.path)
        except BaseException:
            os.unlink(temp)
            raise
        self._items, self._next = items, next_id

    def add(self, title):
        number = self._next
        self._save({**self._items, number: {"id": number, "title": title, "status": "open"}}, number + 1)
        return number

    def set_status(self, item_id, status):
        item = self._items[item_id]
        if status not in STATUSES:
            raise ValueError("bad status")
        self._save({**self._items, item_id: {**item, "status": status}}, self._next)

    def remove(self, item_id):
        items = dict(self._items)
        del items[item_id]
        self._save(items, self._next)

    def list(self, status=None):
        return [dict(self._items[i]) for i in sorted(self._items) if status in (None, self._items[i]["status"])]
