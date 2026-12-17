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
        if action == "jump":
            return True
        if action == "previous":
            self.index = max(0, self.index - 1)
            return True
        self.index += 1
        return self.index < len(self.tracks)


active: ContextVar[Queue | None] = ContextVar("active", default=None)


def browse(q: Queue, action: str):
    import asyncio

    import typer

    from .discovery import registry, results
    from .picker import pick

    if action == "add":
        rows = asyncio.run(results(registry(), typer.prompt("Add track")))
        q.tracks.append(pick("Add to queue", rows, [t.label() for t in rows]))
        return "continue"
    index = pick(
        "Queue",
        list(range(len(q.tracks))),
        [("▶ " if i == q.index else "") + t.label() for i, t in enumerate(q.tracks)],
    )
    choice = pick(
        "Queue action", ["jump", "remove", "clear"], ["Play", "Remove", "Keep current only"]
    )
    if choice == "jump":
        q.index = index
        return "jump"
    if choice == "remove" and index != q.index:
        q.tracks.pop(index)
        if index < q.index:
            q.index -= 1
    if choice == "clear":
        q.tracks = [q.tracks[q.index]]
        q.index = 0
    return "continue"
