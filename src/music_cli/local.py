import asyncio
import json
from pathlib import Path

import mutagen

from .audio import probe
from .errors import MusicError
from .models import Album, Track
from .providers import Provider

AUDIO = {".flac", ".mp3", ".m4a", ".wav", ".opus", ".ogg", ".aac", ".aiff"}
VIDEO = {".mp4", ".mkv", ".webm", ".mov"}


def read(path: Path) -> Track:
    if not path.is_file() or path.suffix.lower() not in AUDIO | VIDEO:
        raise MusicError("Unsupported or missing file.")
    item = mutagen.File(path, easy=True)
    tags = getattr(item, "tags", {}) or {}

    def tag(key):
        return str(tags.get(key, [""])[0])

    def num(key):
        n = tag(key).split("/")[0]
        return int(n) if n.isdigit() else 0

    return Track(
        "local:" + str(path.resolve()),
        tag("title") or path.stem,
        tag("artist"),
        tag("album"),
        tag("date")[:4],
        num("tracknumber"),
        num("discnumber") or 1,
        int(getattr(getattr(item, "info", None), "length", 0)),
        genre=tag("genre"),
        kind="video" if path.suffix.lower() in VIDEO else "track",
    )


class Local(Provider):
    name = "local"
    capabilities = frozenset(["track", "album", "video", "play", "download"])

    def __init__(self, roots: list[str]):
        self.roots = [Path(p).expanduser() for p in roots]

    def scan(self):
        seen = set()
        for root in self.roots:
            for path in root.rglob("*"):
                if path.suffix.lower() not in AUDIO | VIDEO or path in seen:
                    continue
                seen.add(path)
                try:
                    yield read(path)
                except (OSError, mutagen.MutagenError, ValueError, MusicError):
                    continue

    def albums(self):
        groups: dict[str, Album] = {}
        for t in self.scan():
            if not t.album:
                continue
            key = "local:album:" + json.dumps([t.album, t.artist, t.year], ensure_ascii=False)
            groups.setdefault(key, Album(key, t.album, t.artist, year=t.year)).tracks.append(t)
        for a in groups.values():
            a.tracks.sort(key=lambda t: (t.disc, t.number, t.title))
        return groups

    async def search(self, query, limit, kind):
        def find():
            pool = self.albums().values() if kind == "album" else self.scan()
            return [
                t
                for t in pool
                if t.kind == kind
                and all(word in t.label().casefold() for word in query.casefold().split())
            ][:limit]

        return await asyncio.to_thread(find)

    async def get(self, key):
        if key.startswith("local:album:"):
            albums = await asyncio.to_thread(self.albums)
            if key not in albums:
                raise MusicError("Album missing.")
            return albums[key]
        return await asyncio.to_thread(read, Path(key.removeprefix("local:")).expanduser())

    async def formats(self, t, download=False):
        path = Path(t.id.removeprefix("local:"))
        return [await asyncio.to_thread(probe, path)]
