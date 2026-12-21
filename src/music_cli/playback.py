import asyncio
import sys
from contextlib import nullcontext
from contextvars import ContextVar

from .audio import choose, describe
from .config import settings
from .controls import control
from .errors import MusicError
from .models import Media, Track
from .player import Player
from .providers import Registry
from .streams import Preload, audio_pipe
from .timing import mark
from .ui import notice

prepared: ContextVar[Preload | None] = ContextVar("prepared", default=None)


def listen(track: Track, media: Media, *, pipe=False, reuse=False) -> str:
    from .queueing import active

    q = active.get()
    mark("pipe-reuse" if reuse else "pipe-fresh" if pipe else "direct")
    with (
        audio_pipe(track, media, reuse=reuse) if pipe else nullcontext(None) as stream,
        Player(
            q.volume if q else settings().playback.volume,
            track.kind == "video",
            user_agent=media.user_agent,
            stream=stream,
        ) as player,
    ):
        player.ipc.send("request_log_messages", "warn")
        player.ipc.send("loadfile", "fd://0" if pipe else media.url, "replace", request_id=1)
        if track.license_url:
            notice(track.license_url)
        if not (sys.stdin.isatty() and sys.stdout.isatty()):
            notice(track.label() + " " + track.link + "\n" + describe(media))
        result = control(player, track, media, pipe=pipe)
        if result == "error":
            mark("start-error")
        return result


def play_one(sources: Registry, t: Track, quality: str) -> str:
    provider = sources.source(t.id)
    if "play" not in provider.capabilities:
        notice("Open in service: " + t.link)
        return "skip"
    from .queueing import active

    q = active.get()
    preload = prepared.get()
    for attempt in range(2):
        options = preload.take(t.id) if preload else []
        if not options:
            options = asyncio.run(provider.formats(t))
        mark("resolved")
        m = choose(options, quality, t.duration)
        if preload and q and q.repeat != "track" and q.index + 1 < len(q.tracks):
            following = q.tracks[q.index + 1]
            if following.id.startswith("ytmusic:track:"):
                preload.begin(following.id)
        if t.id.startswith("ytmusic:track:"):
            forced = settings().playback.transport == "pipe"
            if not forced:
                result = listen(t, m)
                if result != "error":
                    return result
                if quality == "best":
                    alternate = next((x for x in options if x.codec != m.codec), None)
                    if alternate:
                        notice("Trying alternate audio: " + describe(alternate))
                        result = listen(t, alternate)
                        if result != "error":
                            return result
            notice("Streaming through yt-dlp. Seeking may be unavailable.")
            if forced and m.ext and m.url.startswith("https://"):
                result = listen(t, m, pipe=True, reuse=True)
                if result != "error":
                    return result
                notice("Refreshing the selected audio format…")
            result = listen(t, m, pipe=True)
            if result == "error":
                raise MusicError(
                    "Unable to start YouTube audio. Check music doctor and your audio output."
                )
            return result
        result = listen(t, m)
        if result != "error":
            return result
        if provider.name == "local":
            break
        if attempt == 0:
            notice("Refreshing stream…")
    raise MusicError("Playback failed. Try a different quality.")


def continuous(q):
    """Consume consecutive local entries, yielding back on a skip or queue edit."""
    from pathlib import Path

    from .audio import probe

    with Player(q.volume, gapless=True) as player:
        player.ipc.send(
            "loadfile", q.tracks[q.index].id.removeprefix("local:"), "replace", request_id=1
        )
        while True:
            current = q.tracks[q.index]
            following = q.tracks[q.index + 1] if q.index + 1 < len(q.tracks) else None
            if following and following.kind == "track" and following.id.startswith("local:"):
                player.ipc.send(
                    "loadfile", following.id.removeprefix("local:"), "append-play", request_id=1
                )
            else:
                following = None
            media = probe(Path(current.id.removeprefix("local:")))
            notice(current.label() + " " + describe(media))
            action = control(player, current, media)
            if action == "error":
                notice("Skipped unreadable track: " + current.title, True)
                return "skip"
            if action != "finished" or q.repeat == "track" or not following:
                return action
            if q.index + 1 >= len(q.tracks) or q.tracks[q.index + 1] is not following:
                return action
            q.advance("finished")
            for i in range(7):
                player.ipc.send("unobserve_property", i)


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
    gapless = settings().playback.gapless and quality in {"ask", "best"}
    preload = Preload() if settings().playback.preload else None
    prepared_token = prepared.set(preload)
    token = active.set(q)
    try:
        while True:
            track = q.tracks[q.index]
            try:
                if (
                    gapless
                    and track.kind == "track"
                    and track.id.startswith("local:")
                    and q.index + 1 < len(q.tracks)
                    and q.tracks[q.index + 1].kind == "track"
                    and q.tracks[q.index + 1].id.startswith("local:")
                ):
                    action = continuous(q)
                else:
                    action = play_one(sources, track, q.quality)
            except Exception:  # noqa: BLE001
                if len(q.tracks) == 1:
                    raise
                notice("Skipped unavailable track: " + track.title, True)
                action = "skip"
            if not q.advance(action):
                return action
    finally:
        active.reset(token)
        prepared.reset(prepared_token)
        if preload:
            preload.clear()
