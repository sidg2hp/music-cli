from contextvars import ContextVar
from dataclasses import dataclass

from .models import Track


@dataclass
class Queue:
    tracks: list[Track]
    index: int = 0
    repeat: str = "off"
    failures: int = 0
    equalizer: str = ""
    position: float = 0
    volume: int = 80
    quality: str = "ask"
    original: list[Track] | None = None

    def __post_init__(self):
        # The live lyrics toggle is not consent to fetch lyrics in a later session.
        self.lyrics_enabled: bool | None = None

    def shuffle(self):
        import random

        current = self.tracks[self.index]
        if self.original is None:
            self.original = self.tracks.copy()
            self.tracks.pop(self.index)
            random.shuffle(self.tracks)
            self.tracks.insert(0, current)
            self.index = 0
        else:
            self.tracks = self.original
            self.original = None
            self.index = next(i for i, t in enumerate(self.tracks) if t is current)

    def advance(self, action):
        self.position = 0
        if action in {"quit", "back"}:
            return False
        self.failures = self.failures + 1 if action == "skip" else 0
        if self.failures >= len(self.tracks):
            return False
        if action == "finished" and self.repeat == "track":
            return True
        if action == "jump":
            return True
        if action == "previous":
            self.index = max(0, self.index - 1)
            return True
        self.index += 1
        if self.repeat == "radio" and self.index == len(self.tracks):
            import random

            last = self.tracks[-1]
            random.shuffle(self.tracks)
            if len(self.tracks) > 1 and self.tracks[0].id == last.id:
                self.tracks[0], self.tracks[-1] = self.tracks[-1], self.tracks[0]
            self.index = 0
        if self.repeat == "queue":
            self.index %= len(self.tracks)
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
        if q.original is not None:
            q.original.append(q.tracks[-1])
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
        removed = q.tracks.pop(index)
        if q.original is not None:
            q.original.remove(removed)
        if index < q.index:
            q.index -= 1
    if choice == "clear":
        q.tracks = [q.tracks[q.index]]
        q.original = None
        q.index = 0
    return "continue"


class ListeningRequest:
    """Resolve a replacement queue off the input thread. Only the player applies it."""

    def __init__(self, seed: Track, album: bool):
        import threading

        self.seed = seed
        self.album = album
        self.tracks: list[Track] = []
        self.worker = threading.Thread(target=self.lookup, daemon=True)
        self.worker.start()

    def lookup(self):
        from .albums import from_recording
        from .discovery import registry
        from .recommend import mix_tracks

        try:
            sources = registry()
            if self.album:
                self.tracks = from_recording(sources, self.seed).tracks
            elif related := mix_tracks(sources, self.seed, 25):
                self.tracks = [self.seed, *related]
        except Exception:
            # The current queue stays intact if this optional lookup fails.
            return

    def apply(self, q: Queue, state):
        if not self.tracks or q.tracks[q.index] is not self.seed:
            state.values["message"] = "Album unavailable" if self.album else "No mix found"
            return
        q.tracks = self.tracks
        q.index = 0
        q.original = None
        q.failures = 0
        q.repeat = "off"
        if q.quality == "ask":
            q.quality = "best"
        if self.album:
            state.outcome = "jump"
        else:
            state.values["message"] = f"Mix · {len(q.tracks)} songs"
