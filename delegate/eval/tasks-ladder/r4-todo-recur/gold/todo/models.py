import datetime
from dataclasses import dataclass


@dataclass
class Task:
    id: int
    title: str
    done: bool = False
    due: datetime.date | None = None
    repeat: str | None = None
