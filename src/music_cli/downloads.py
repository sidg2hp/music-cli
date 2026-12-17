import asyncio

from .errors import MusicError
from .models import Media, Track
from .providers import Registry


def options(sources: Registry, t: Track) -> list[Media]:
    p = sources.source(t.id)
    formats = asyncio.run(p.formats(t, download=True)) if "download" in p.capabilities else []
    if not formats:
        raise MusicError("Download unavailable: " + (t.link or t.title))
    return formats
