import asyncio

from .config import settings
from .discovery import registry, results
from .errors import MusicError
from .ui import notice


def artist(query: str, source: str = ""):
    """List matching artists' albums and songs with IDs for playback."""
    sources = registry()
    limit = settings().search.limit
    count = 0
    for kind in ("album", "track"):
        rows = asyncio.run(results(sources, query, kind, source, limit))
        matches = [
            t for t in rows if all(w in t.artist.casefold() for w in query.casefold().split())
        ]
        if matches:
            notice("Albums" if kind == "album" else "Songs")
            for t in matches:
                notice(f"{t.label()}   {t.id}")
            count += len(matches)
    if not count:
        raise MusicError("No artist match in enabled catalogues.")
