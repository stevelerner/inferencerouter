"""Library events (talks, story time) with sign-ups and a waiting list. Stored in <db>.events.json."""
import datetime
import json
from dataclasses import dataclass, field
from pathlib import Path

from . import dates, validation
from .errors import LibraryError


@dataclass
class Event:
    id: int
    title: str
    day: datetime.date
    capacity: int
    attendees: list = field(default_factory=list)     # member ids, in sign-up order
    waiting: list = field(default_factory=list)       # member ids, first come first served
    cancelled: bool = False


class Events:
    def __init__(self, db_path):
        self.path = Path(str(db_path) + ".events.json")
        self.events, self.next_id = {}, 1
        if self.path.exists():
            data = json.loads(self.path.read_text())
            self.next_id = data["next_id"]
            for r in data["events"]:
                self.events[r["id"]] = Event(r["id"], r["title"], dates.from_json(r["day"]), r["capacity"],
                                             r["attendees"], r["waiting"], r["cancelled"])

    def save(self):
        rows = [{"id": e.id, "title": e.title, "day": dates.to_json(e.day), "capacity": e.capacity,
                 "attendees": e.attendees, "waiting": e.waiting, "cancelled": e.cancelled}
                for e in sorted(self.events.values(), key=lambda e: e.id)]
        self.path.write_text(json.dumps({"next_id": self.next_id, "events": rows}, indent=2) + "\n")

    def get(self, event_id):
        e = self.events.get(event_id)
        if e is None:
            raise LibraryError(f"no event {event_id}")
        return e

    def create(self, title, day, capacity, today):
        if day < today:
            raise LibraryError("event day is in the past")
        e = Event(self.next_id, validation.clean_text(title, "title"), day, validation.check_count(capacity, "capacity", 1))
        self.events[e.id] = e
        self.next_id += 1
        self.save()
        return e

    def sign_up(self, store, event_id, member_id, today):
        """Returns "attending" or "waiting"."""
        from .members import active_member
        active_member(store, member_id)
        e = self.get(event_id)
        if e.cancelled or e.day < today:
            raise LibraryError(f"event {event_id} is closed")
        if member_id in e.attendees or member_id in e.waiting:
            raise LibraryError(f"member {member_id} is already signed up")
        if len(e.attendees) < e.capacity:
            e.attendees.append(member_id)
            status = "attending"
        else:
            e.waiting.append(member_id)
            status = "waiting"
        self.save()
        return status

    def withdraw(self, event_id, member_id):
        """Leave the event or its waiting list. A freed seat goes to the first person waiting, who is returned."""
        e = self.get(event_id)
        promoted = None
        if member_id in e.attendees:
            e.attendees.remove(member_id)
            if e.waiting:
                promoted = e.waiting.pop(0)
                e.attendees.append(promoted)
        elif member_id in e.waiting:
            e.waiting.remove(member_id)
        else:
            raise LibraryError(f"member {member_id} is not signed up")
        self.save()
        return promoted

    def cancel(self, event_id):
        e = self.get(event_id)
        e.cancelled = True
        self.save()
        return e.attendees + e.waiting

    def upcoming(self, today):
        return sorted((e for e in self.events.values() if not e.cancelled and e.day >= today), key=lambda e: (e.day, e.id))
