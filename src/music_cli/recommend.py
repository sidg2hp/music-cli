import asyncio

from .audio import queue_quality
from .config import settings
from .discovery import registry, results
from .errors import MusicError
from .models import Track
from .picker import pick
from .ui import notice
from .youtube import YouTube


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


def related_tracks(sources, seed: Track, limit: int):
    p = sources.source(seed.id)
    if "play" not in p.capabilities:
        raise MusicError("Use a playable recording as the seed.")
    if p.name == "local":
        pool = p.scan()
    else:

        async def candidates():
            found = []
            for term in dict.fromkeys([seed.artist, seed.genre, seed.album]):
                if term:
                    found.extend(await p.search(term, 50, "track"))
                if len({t.id for t in found}) > limit:
                    break
            return found

        pool = asyncio.run(candidates())

    def rank(t):
        return sum(
            weight
            for field, weight in (("artist", 4), ("genre", 3), ("album", 2))
            if getattr(seed, field)
            and getattr(seed, field).casefold() == getattr(t, field).casefold()
        )

    by_id = {t.id: t for t in pool if t.kind == "track" and t.id != seed.id and rank(t)}
    return sorted(by_id.values(), key=lambda t: (-rank(t), t.disc, t.number, t.title))[:limit]


def mix_tracks(sources, seed, limit):
    provider = sources.source(seed.id)
    if isinstance(provider, YouTube):
        try:
            tracks = asyncio.run(provider.radio_tracks(seed, limit))
        except Exception:  # Song radio is optional. Keep metadata discovery available.
            tracks = []
        if tracks:
            return tracks
    return related_tracks(sources, seed, limit)


def station(query, source, limit, *, first=False, use_radio=False):
    if not 1 <= limit <= 100:
        raise MusicError("Choose a limit between 1 and 100.")
    sources = registry()
    rows = asyncio.run(results(sources, query, source=source, limit=settings().search.limit))
    rows = [
        t for t in rows if t.kind == "track" and "play" in sources.source(t.id).capabilities
    ]
    seed = rows[0] if first and rows else pick("Start with", rows, [t.label() for t in rows])
    related = (mix_tracks if use_radio else related_tracks)(sources, seed, limit)
    if not related:
        raise MusicError("No related tracks. Try a song with artist, album or genre metadata.")
    return sources, seed, related


def similar(query: str, source: str = "", limit: int = 15):
    """Find recordings with shared metadata within the same provider."""
    _, _, related = station(query, source, limit)
    for t in related:
        notice(t.label() + "   " + t.id)


def radio(
    query: str,
    source: str = "",
    limit: int = 25,
    background: bool = False,
    once: bool = False,
    quality: str = "",
    first: bool = False,
    list_only: bool = False,
):
    """Start with a seed and continue with related songs. Reshuffle at the end."""
    from .commands import start
    from .playback import run_queue

    sources, seed, related = station(query, source, limit, first=first, use_radio=True)
    tracks = [seed, *related]
    if list_only:
        for i, t in enumerate(tracks, 1):
            notice(f"{i:02}. {t.label()}   {t.id}")
        return
    mode = "off" if once else "radio"
    quality = quality or queue_quality()
    if background:
        return start(sources, tracks, quality, mode, False)
    return run_queue(sources, tracks, quality, mode, False)


def mix(
    query: str,
    source: str = "",
    limit: int = 25,
    first: bool = False,
    list_only: bool = False,
    background: bool = False,
    quality: str = "",
):
    """Play one ordered mix, starting with the selected recording."""
    return radio(
        query,
        source,
        limit,
        background,
        once=True,
        quality=quality,
        first=first,
        list_only=list_only,
    )
