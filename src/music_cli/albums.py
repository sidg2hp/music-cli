import asyncio

from .config import settings
from .discovery import results
from .errors import MusicError
from .matching import normalize
from .models import Album, Track
from .picker import pick
from .providers import Registry
from .youtube import YouTube


def _load(sources: Registry, item: Track) -> Album:
    if isinstance(item, Album) and item.tracks:
        return item
    album = asyncio.run(sources.source(item.id).get(item.id))
    if not isinstance(album, Album) or not album.tracks:
        raise MusicError("Choose an album with playable tracks.")
    return album


def from_recording(sources: Registry, track: Track) -> Album:
    provider = sources.source(track.id)
    if "album" not in provider.capabilities:
        raise MusicError("This source does not provide albums.")
    if isinstance(provider, YouTube):
        key = asyncio.run(provider.release_id(track))
        return _load(sources, Album(key, track.album))
    if not track.album:
        raise MusicError("Missing album metadata. Try music album with a title.")
    choices = asyncio.run(provider.search(track.album, 25, "album"))
    for choice in choices:
        if not isinstance(choice, Album) or normalize(choice.title) != normalize(track.album):
            continue
        if not choice.id.startswith(provider.name + ":"):
            continue
        album = _load(sources, choice)
        if any(t.id == track.id for t in album.tracks):
            return album
    raise MusicError("Could not match this recording to an album on the same source.")


def release(
    sources: Registry, query: str, *, source="", first=False, from_track=False
) -> Album:
    kind = "track" if from_track else "album"
    choices = asyncio.run(results(sources, query, kind, source, settings().search.limit))
    prompt = "Select recording" if from_track else "Select release"
    selected = (
        choices[0] if first and choices else pick(prompt, choices, [t.label() for t in choices])
    )
    if from_track and not isinstance(selected, Album):
        return from_recording(sources, selected)
    return _load(sources, selected)


def listing(album: Album):
    return "\n".join(
        f"{t.disc}.{t.number or i:02}   {t.label()}" for i, t in enumerate(album.tracks, 1)
    )
