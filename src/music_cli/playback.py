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
    from .queueing import active

    q = active.get()
    with Player(q.volume if q else settings().playback.volume, track.kind == "video") as player:
        player.ipc.send("loadfile", media.url, "replace", request_id=1)
        if track.license_url:
            notice(track.license_url)
        notice(track.label() + " " + track.link + "\n" + describe(media))
        return control(player, track, media)


def play_one(sources: Registry, t: Track, quality: str) -> str:
    provider = sources.source(t.id)
    if "play" not in provider.capabilities:
        notice("Open in service: " + t.link)
        return "skip"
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


def run_queue(sources, tracks, quality, repeat="off", shuffle=False, session=None):
    from .queueing import Queue, active

    if not tracks:
        raise MusicError("No playable tracks.")
    if repeat not in {"off", "track", "queue", "radio"}:
        raise MusicError("Choose repeat off, track or queue.")
    q = session or Queue(
        tracks.copy(), repeat=repeat, volume=settings().playback.volume, quality=quality
    )
    if shuffle:
        q.shuffle()
    token = active.set(q)
    try:
        while True:
            track = q.tracks[q.index]
            try:
                action = play_one(sources, track, quality)
            except Exception:  # noqa: BLE001
                if len(q.tracks) == 1:
                    raise
                notice("Skipped unavailable track: " + track.title, True)
                action = "skip"
            if not q.advance(action):
                return action
    finally:
        active.reset(token)
