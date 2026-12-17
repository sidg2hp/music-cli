import asyncio

from .config import settings
from .discovery import results
from .errors import MusicError
from .models import Album
from .picker import pick
from .providers import Registry


def release(sources: Registry, query: str) -> Album:
    choices = asyncio.run(results(sources, query, "album", limit=settings().search.limit))
    selected = pick("Select release", choices, [t.label() for t in choices])
    if isinstance(selected, Album) and selected.tracks:
        return selected
    album = asyncio.run(sources.source(selected.id).get(selected.id))
    if not isinstance(album, Album):
        raise MusicError("Choose an album ID.")
    return album


def listing(album: Album):
    return "\n".join(
        f"{t.disc}.{t.number or i:02}   {t.label()}" for i, t in enumerate(album.tracks, 1)
    )
