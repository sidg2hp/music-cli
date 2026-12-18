"""Local sidecars and optional synchronized lyrics for streamed recordings."""

import re
import threading
from bisect import bisect_right
from pathlib import Path

import httpx
import typer

from .errors import MusicError
from .local import AUDIO
from .matching import normalize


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


def online(track):
    title = re.sub(
        r"(?i)\s*(?:[-–]|\()\s*(?:\d{4} )?remaster(?:ed)?(?: \d{4})?\)?$", "", track.title
    )
    if not title or not track.artist or not track.duration:
        return "Missing track metadata for lyrics."
    response = httpx.get(
        "https://lrclib.net/api/search",
        params={"track_name": title, "artist_name": track.artist},
        headers={"User-Agent": "music-cli/0.7 (https://github.com/sidg2hp/music-cli)"},
        timeout=6,
    )
    response.raise_for_status()
    matches = []
    for row in response.json():
        if not row.get("syncedLyrics") or normalize(row.get("artistName") or "") != normalize(
            track.artist
        ):
            continue
        if normalize(row.get("trackName") or "") not in {
            normalize(title),
            normalize(track.title),
        }:
            continue
        delta = abs(float(row.get("duration") or 0) - track.duration)
        if delta <= 3:
            matches.append(
                (
                    normalize(row.get("albumName") or "") != normalize(track.album),
                    delta,
                    row["syncedLyrics"],
                )
            )
    for _, _, text in sorted(matches):
        clean = "".join(c for c in text if c.isprintable() or c == "\n")
        timeline = Timeline(clean)
        if timeline.times:
            return timeline
    return "No synchronized lyrics matched."


class Pending:
    def __init__(self, track):
        self.result: Timeline | str = "Looking up synced lyrics…"

        def fetch():
            try:
                self.result = online(track)
            except (httpx.HTTPError, ValueError, TypeError, AttributeError, KeyError):
                self.result = "Lyrics service unavailable."

        threading.Thread(target=fetch, daemon=True).start()

    def current(self, seconds):
        value = self.result
        return value if isinstance(value, str) else value.current(seconds)


def toggle(track, state):
    if state.values.get("lyrics"):
        state.values.pop("lyrics")
        return
    if not track.id.startswith("local:"):
        from .storage import private

        state.values["lyrics"] = (
            "Online lyrics disabled in private mode." if private.get() else Pending(track)
        )
        return
    try:
        state.values["lyrics"] = Timeline(sidecar(Path(track.id.removeprefix("local:"))))
    except (MusicError, OSError, ValueError) as exc:
        state.values["lyrics"] = (
            str(exc) if isinstance(exc, MusicError) else "Cannot read lyrics."
        )
