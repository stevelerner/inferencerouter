import json
import os


class TodoStore:
    def __init__(self, path):
        self.path = path
        self.items = []
        if os.path.exists(path):
            with open(path) as f:
                self.items = json.load(f)

    def _save(self):
        with open(self.path, "w") as f:
            json.dump(self.items, f)

    def add(self, title):
        self.items.append({"title": title, "done": False})
        self._save()

    def finish(self, index):
        self.items[index]["done"] = True
        self._save()

    def list(self):
        return list(self.items)
