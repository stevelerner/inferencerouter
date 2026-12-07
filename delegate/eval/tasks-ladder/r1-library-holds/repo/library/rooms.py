"""Meeting room bookings. Kept apart from the main store in their own JSON file next to it (<db>.rooms.json),
because the rooms desk runs on a different schedule from lending."""
import datetime
import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import dates
from .errors import LibraryError

ROOMS = {"study-1": 2, "study-2": 4, "seminar": 20}      # room -> seats
OPEN, CLOSE = datetime.time(9, 0), datetime.time(21, 0)
SLOT_MINUTES = 30
MAX_HOURS_PER_DAY = 3                                     # per member, all rooms together


@dataclass
class Booking:
    id: int
    room: str
    member_id: str
    day: datetime.date
    start: datetime.time
    end: datetime.time
    people: int

    def minutes(self):
        return (self.end.hour * 60 + self.end.minute) - (self.start.hour * 60 + self.start.minute)

    def overlaps(self, other):
        return self.room == other.room and self.day == other.day and self.start < other.end and other.start < self.end


def parse_time(text):
    """HH:MM, 24-hour, on a SLOT_MINUTES boundary."""
    m = re.fullmatch(r"([01][0-9]|2[0-3]):([0-5][0-9])", text) if isinstance(text, str) else None
    if not m or int(m.group(2)) % SLOT_MINUTES:
        raise LibraryError(f"bad time {text!r}: use HH:MM on the half hour")
    return datetime.time(int(m.group(1)), int(m.group(2)))


class RoomBook:
    def __init__(self, db_path):
        self.path = Path(str(db_path) + ".rooms.json")
        self.bookings, self.next_id = {}, 1
        if self.path.exists():
            data = json.loads(self.path.read_text())
            self.next_id = data["next_id"]
            for r in data["bookings"]:
                self.bookings[r["id"]] = Booking(r["id"], r["room"], r["member_id"], dates.from_json(r["day"]),
                                                 parse_time(r["start"]), parse_time(r["end"]), r["people"])

    def save(self):
        rows = [{"id": b.id, "room": b.room, "member_id": b.member_id, "day": dates.to_json(b.day),
                 "start": b.start.strftime("%H:%M"), "end": b.end.strftime("%H:%M"), "people": b.people}
                for b in sorted(self.bookings.values(), key=lambda b: b.id)]
        self.path.write_text(json.dumps({"next_id": self.next_id, "bookings": rows}, indent=2) + "\n")

    def book(self, store, room, member_id, day, start, end, people, today):
        from .members import active_member
        active_member(store, member_id)
        if room not in ROOMS:
            raise LibraryError(f"no room {room!r}; rooms: {', '.join(sorted(ROOMS))}")
        if day < today:
            raise LibraryError("cannot book a day in the past")
        if not (OPEN <= start < end <= CLOSE):
            raise LibraryError(f"bookings must be between {OPEN:%H:%M} and {CLOSE:%H:%M}, end after start")
        if not 1 <= people <= ROOMS[room]:
            raise LibraryError(f"{room} seats 1 to {ROOMS[room]}")
        new = Booking(self.next_id, room, member_id, day, start, end, people)
        clash = [b for b in self.bookings.values() if b.overlaps(new)]
        if clash:
            raise LibraryError(f"{room} is booked then (booking {clash[0].id})")
        used = sum(b.minutes() for b in self.bookings.values() if b.member_id == member_id and b.day == day)
        if used + new.minutes() > MAX_HOURS_PER_DAY * 60:
            raise LibraryError(f"member {member_id} can book at most {MAX_HOURS_PER_DAY} hours a day")
        self.bookings[new.id] = new
        self.next_id += 1
        self.save()
        return new

    def cancel(self, booking_id, member_id):
        b = self.bookings.get(booking_id)
        if b is None or b.member_id != member_id:
            raise LibraryError(f"no booking {booking_id} for {member_id}")
        del self.bookings[booking_id]
        self.save()

    def day_sheet(self, day):
        """Bookings on day, by room then start time, as "HH:MM-HH:MM room member (people)" lines."""
        rows = sorted((b for b in self.bookings.values() if b.day == day), key=lambda b: (b.room, b.start))
        return "\n".join(f"{b.start:%H:%M}-{b.end:%H:%M} {b.room} {b.member_id} ({b.people})" for b in rows) or "no bookings"

    def free_slots(self, room, day):
        """Free SLOT_MINUTES slots in room on day as "HH:MM" start times."""
        taken = [b for b in self.bookings.values() if b.room == room and b.day == day]
        out, t = [], datetime.datetime.combine(day, OPEN)
        end = datetime.datetime.combine(day, CLOSE)
        while t < end:
            s = t.time()
            if not any(b.start <= s < b.end for b in taken):
                out.append(f"{s:%H:%M}")
            t += datetime.timedelta(minutes=SLOT_MINUTES)
        return out
