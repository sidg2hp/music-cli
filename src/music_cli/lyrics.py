"""Read user-supplied lyrics beside local audio files."""

import re
from bisect import bisect_right
from pathlib import Path

import typer

from .errors import MusicError
from .local import AUDIO


def sidecar(path: Path):
    for suffix in (".lrc", ".txt"):
        file = path.with_suffix(suffix)
        if file.is_file() and not file.is_symlink():
            if file.stat().st_size > 1024 * 1024:
                raise MusicError("Lyrics file exceeds 1 MiB.")
            try:
                return file.read_text("utf-8-sig")
            except UnicodeError:
                raise MusicError("Use UTF-8 text for lyrics.") from None
    raise MusicError("Place a matching .lrc or .txt file beside the recording.")


def lyrics(path: Path):
    """Print a local file's matching .lrc or .txt lyrics."""
    path = path.expanduser()
    if not path.is_file() or path.suffix.lower() not in AUDIO:
        raise MusicError("Choose a local audio file.")
    typer.echo(sidecar(path))


STAMP = re.compile(r"\[(\d+):([0-5]\d)(?:[.:](\d{1,3}))?\]")


class Timeline:
    def __init__(self, text: str):
        events = []
        offset = re.search(r"\[offset:([+-]?\d+)\]", text, re.I)
        shift = int(offset[1]) / 1000 if offset else 0
        for line in text.splitlines():
            for match in STAMP.finditer(line):
                at = int(match[1]) * 60 + int(match[2]) + float("0." + (match[3] or "0"))
                events.append((at - shift, STAMP.sub("", line).strip()))
        events.sort(key=lambda pair: pair[0])
        self.times = [at for at, _ in events]
        self.lines = [line for _, line in events]

    def current(self, seconds: float) -> str:
        i = bisect_right(self.times, seconds) - 1
        if not self.lines:
            return "No timestamps. Use music lyrics FILE for plain text."
        return self.lines[i] if i >= 0 else "…"


def toggle(track, state):
    if state.values.get("lyrics"):
        state.values.pop("lyrics")
        return
    if not track.id.startswith("local:"):
        state.values["lyrics"] = "Lyrics require a local sidecar."
        return
    try:
        state.values["lyrics"] = Timeline(sidecar(Path(track.id.removeprefix("local:"))))
    except (MusicError, OSError, ValueError) as exc:
        state.values["lyrics"] = (
            str(exc) if isinstance(exc, MusicError) else "Cannot read lyrics."
        )
