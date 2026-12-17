import asyncio

from .discovery import registry, results
from .errors import MusicError
from .models import Media
from .picker import pick
from .ui import notice


def video(query: str, resolution: str = "ask", source: str = ""):
    """Choose a video or view its official service link."""
    sources = registry()
    rows = asyncio.run(results(sources, query, "video", source))
    t = pick(
        "Videos",
        [r for r in rows if r.kind == "video"],
        [r.label() for r in rows if r.kind == "video"],
    )
    watch(sources, t, resolution)


def resolution(options: list[Media], requested: str):
    options = sorted(options, key=lambda m: m.height, reverse=True)
    if not options:
        raise MusicError("No video stream available.")
    if requested == "best":
        return options[0]
    if requested == "ask":
        return pick(
            "Resolution", options, [f"{m.height}p" if m.height else "Original" for m in options]
        )
    for media in options:
        if media.height and str(media.height) == requested.removesuffix("p"):
            return media
    raise MusicError("Resolution unavailable. Choose best or ask.")


def watch(sources, t, requested):
    import os
    import sys

    from .playback import listen

    p = sources.source(t.id)
    if "play" not in p.capabilities:
        notice("Open in service: " + t.link)
        return
    if sys.platform.startswith("linux") and not (
        os.getenv("DISPLAY") or os.getenv("WAYLAND_DISPLAY")
    ):
        raise MusicError("No graphical display. Use audio playback or enable WSLg.")
    m = resolution(asyncio.run(p.formats(t)), requested)
    if listen(t, m) == "error":
        raise MusicError("Video playback failed.")
