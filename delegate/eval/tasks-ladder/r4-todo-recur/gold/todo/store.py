import datetime
import json
from pathlib import Path

from .models import Task


class Store:
    """Tasks kept in one JSON file: {"next_id": n, "tasks": [{"id", "title", "done", "due", "repeat"}, ...]}."""

    def __init__(self, path):
        self.path = Path(path)
        self.tasks, self.next_id = {}, 1
        if self.path.exists():
            data = json.loads(self.path.read_text())
            self.next_id = data["next_id"]
            for row in data["tasks"]:
                due = row.get("due")
                self.tasks[row["id"]] = Task(row["id"], row["title"], row["done"],
                                             datetime.date.fromisoformat(due) if due else None, row.get("repeat"))

    def save(self):
        rows = [{"id": t.id, "title": t.title, "done": t.done, "due": t.due.isoformat() if t.due else None,
                 "repeat": t.repeat}
                for t in sorted(self.tasks.values(), key=lambda t: t.id)]
        self.path.write_text(json.dumps({"next_id": self.next_id, "tasks": rows}, indent=2))
