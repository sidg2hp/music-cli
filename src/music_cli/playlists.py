"""User-owned playlists. Persist recording identity and labels, never stream URLs."""

import asyncio
import json
import sqlite3
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

import typer

from .albums import release
from .commands import start
from .config import settings
from .discovery import registry, results
from .errors import MusicError
from .models import Album, Track
from .picker import pick
from .playback import run_queue
from .storage import database
from .ui import notice

app = typer.Typer(help="Manage ordered local playlists.", no_args_is_help=True)


@contextmanager
def catalog():
    with database() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS playlists(name TEXT PRIMARY KEY, tracks TEXT NOT NULL)"
        )
        db.execute("BEGIN IMMEDIATE")
        yield db


def read(db, name: str) -> list[Track]:
    row = db.execute("SELECT tracks FROM playlists WHERE name=?", (name,)).fetchone()
    if row is None:
        raise MusicError(f"No playlist named {name}.")
    return [Track(**t) for t in json.loads(row[0])]


def save(db, name, tracks, create=False):
    if not name.strip():
        raise MusicError("Choose a playlist name.")
    payload = json.dumps([asdict(t) for t in tracks])
    if create:
        try:
            db.execute("INSERT INTO playlists VALUES(?,?)", (name, payload))
        except sqlite3.IntegrityError:
            raise MusicError("Playlist already exists.") from None
    else:
        db.execute("UPDATE playlists SET tracks=? WHERE name=?", (payload, name))


@app.command()
def create(name: str):
    """Create an empty playlist."""
    with catalog() as db:
        save(db, name, [], True)
    notice(f"Created {name}")


@app.command("list")
def names():
    """List playlists and track counts."""
    with catalog() as db:
        for name, tracks in db.execute("SELECT * FROM playlists ORDER BY name"):
            notice(f"{name} · {len(json.loads(tracks))} tracks")


@app.command()
def show(name: str):
    """Show positions, titles and IDs."""
    with catalog() as db:
        tracks = read(db, name)
    for i, t in enumerate(tracks, 1):
        notice(f"{i}. {t.label()}   {t.id}")
    if not tracks:
        notice("Empty playlist.")


@app.command()
def add(name: str, query: str, album: bool = False, source: str = ""):
    """Append a track, path, exact ID or --album in disc order."""
    with catalog() as db:
        read(db, name)
    sources = registry()
    selected: Track
    if album:
        if source:
            raise MusicError("For a specific album provider, use its exact album ID.")
        selected = release(sources, query)
    else:
        rows = asyncio.run(
            results(sources, query, source=source, limit=settings().search.limit)
        )
        selected = pick("Add to playlist", rows, [t.label() for t in rows])
    items = selected.tracks if isinstance(selected, Album) else [selected]
    if not items or any(
        t.kind != "track" or "play" not in sources.source(t.id).capabilities for t in items
    ):
        raise MusicError("Choose a playable recording or album.")
    with catalog() as db:
        save(db, name, read(db, name) + items)
    notice(f"Added {len(items)} to {name}")


@app.command()
def remove(name: str, position: int):
    """Remove a single entry by its one-based position."""
    with catalog() as db:
        tracks = read(db, name)
        if not 1 <= position <= len(tracks):
            raise MusicError("Position out of range.")
        removed = tracks.pop(position - 1)
        save(db, name, tracks)
    notice(f"Removed {removed.title}")


@app.command()
def delete(name: str):
    """Delete a playlist after confirmation. Audio files are untouched."""
    if typer.confirm(f"Delete playlist {name}?"):
        with catalog() as db:
            read(db, name)
            db.execute("DELETE FROM playlists WHERE name=?", (name,))


@app.command()
def play(
    name: str,
    shuffle: bool = False,
    repeat: str = "off",
    quality: str = "",
    background: bool = False,
):
    """Play saved tracks without changing their stored order."""
    with catalog() as db:
        tracks = read(db, name)
    if not tracks:
        raise MusicError("Playlist is empty.")
    sources = registry()
    if background:
        return start(sources, tracks, quality, repeat, shuffle)
    run_queue(sources, tracks, quality or settings().playback.quality, repeat, shuffle)


@app.command("import")
def import_file(name: str, path: Path):
    """Create a new playlist from local M3U8 entries. Relative paths use the file's directory."""
    import re

    from mutagen import MutagenError

    from .local import read as read_file

    path = path.expanduser().resolve()
    if not path.is_file():
        raise MusicError("Playlist file not found.")
    items = []
    for i, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "://" in line or line.startswith(("//", "\\\\")) or re.match("^[a-zA-Z]{2,}:", line):
            raise MusicError(f"Only local audio paths are supported (line {i}).")
        try:
            t = read_file((path.parent / line).resolve())
        except (MusicError, OSError, MutagenError, ValueError) as exc:
            raise MusicError(f"Missing or unreadable recording on line {i}.") from exc
        if t.kind != "track":
            raise MusicError(f"Expected audio on line {i}.")
        items.append(t)
    if not items:
        raise MusicError("No audio entries.")
    with catalog() as db:
        save(db, name, items, True)
    notice(f"Imported {len(items)} tracks into {name}")


@app.command("export")
def export_file(name: str, path: Path):
    """Write a portable local M3U8 without overwriting existing files."""
    import os

    path = path.expanduser().resolve()
    with catalog() as db:
        tracks = read(db, name)
    if not tracks:
        raise MusicError("Playlist is empty.")
    lines = ["#EXTM3U"]
    for t in tracks:
        if not t.id.startswith("local:"):
            raise MusicError(
                "Only local playlists can be exported. Online IDs are not portable files."
            )
        src = Path(t.id.removeprefix("local:"))
        try:
            entry = Path(os.path.relpath(src, path.parent)).as_posix()
        except ValueError:
            entry = src.as_posix()
        if len(entry.splitlines()) != 1 or entry.strip() != entry:
            raise MusicError("Path cannot be represented safely in M3U8.")
        label = " ".join(t.title.splitlines())
        lines.extend(
            [f"#EXTINF:{t.duration},{label}", "./" + entry if entry.startswith("#") else entry]
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x", encoding="utf8", newline="\n") as f:
            f.write("\n".join(lines) + "\n")
    except FileExistsError:
        raise MusicError("Destination already exists.") from None
    notice(str(path))


@app.command("spotify")
def import_spotify(name: str, url: str, limit: int = 100):
    """Create a local list from up to 100 visible public Spotify entries."""
    from .spotify import playlist

    if not 1 <= limit <= 100:
        raise MusicError("Choose a limit between 1 and 100.")
    with catalog() as db:
        if db.execute("SELECT 1 FROM playlists WHERE name=?", (name,)).fetchone():
            raise MusicError("Playlist already exists.")
    items, skipped = asyncio.run(playlist(registry().source("ytmusic"), url, limit))
    with catalog() as db:
        save(db, name, items, True)
    notice(f"Imported {len(items)} into {name}. Skipped {skipped}.")
