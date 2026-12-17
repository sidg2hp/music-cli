import asyncio

from .discovery import registry, results
from .picker import pick
from .ui import notice


def video(query: str):
    """Choose a video or view its official service link."""
    sources = registry()
    rows = asyncio.run(results(sources, query, "video"))
    t = pick(
        "Videos",
        [r for r in rows if r.kind == "video"],
        [r.label() for r in rows if r.kind == "video"],
    )
    notice(t.label() + " " + t.link)
