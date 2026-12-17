import asyncio

from .audio import choose, describe
from .config import settings
from .controls import control
from .errors import MusicError
from .models import Media, Track
from .player import Player
from .providers import Registry
from .ui import notice


def listen(track: Track, media: Media) -> str:
    with Player(settings().playback.volume, track.kind == "video") as player:
        player.ipc.send("loadfile", media.url, "replace", request_id=1)
        notice(track.label() + " " + track.link + "\n" + describe(media))
        return control(player, track, media)


def play_one(sources: Registry, t: Track, quality: str) -> str:
    provider = sources.source(t.id)
    if "play" not in provider.capabilities:
        notice("Open in service: " + t.link)
        return "next"
    for attempt in range(2):
        options = asyncio.run(provider.formats(t))
        m = choose(options, quality, t.duration)
        result = listen(t, m)
        if result != "error":
            return result
        if provider.name == "local":
            break
        notice("Refreshing stream…")
    raise MusicError("Playback failed. Try a different quality.")
