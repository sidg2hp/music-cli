from contextvars import ContextVar
from dataclasses import dataclass

from .models import Track


@dataclass
class Queue:
    tracks: list[Track]
    index: int = 0

    def advance(self, action):
        if action in {"quit", "back"}:
            return False
        self.index += 1
        return self.index < len(self.tracks)


active: ContextVar[Queue | None] = ContextVar("active", default=None)
