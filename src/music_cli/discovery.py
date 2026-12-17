import asyncio
import os
from pathlib import Path

from .archive import Archive
from .config import settings
from .errors import MusicError
from .jamendo import Jamendo
from .local import Local
from .models import Track
from .providers import Provider, Registry
from .ui import notice
from .youtube import YouTube


def registry():
    cfg = settings().search
    sources = Registry()
    sources.add(Local(cfg.directories))
    if cfg.archive:
        sources.add(Archive())
    if token := os.getenv("JAMENDO_CLIENT_ID"):
        sources.add(Jamendo(token))
    if cfg.experimental:
        try:
            sources.add(YouTube())
        except MusicError as e:
            notice(str(e), True)
    return sources


async def results(
    sources: Registry, query: str, kind="track", source="", limit=15
) -> list[Track]:
    if ":" in query and query.partition(":")[0] in {"local", "archive", "jamendo", "ytmusic"}:
        if source and source != query.partition(":")[0]:
            raise MusicError("Recording ID conflicts with --source.")
        return [await sources.source(query).get(query)]
    if query and len(query) < 240 and Path(query).expanduser().is_file() and "local" in sources:
        if source and source != "local":
            raise MusicError("Use --source local for a file.")
        return [await sources["local"].get("local:" + query)]
    if not source and ("\\" in query or "/" in query or query.startswith("~")):
        raise MusicError("File not found. Check the path or use an explicit search source.")
    pool = [sources.source(source)] if source else list(sources.values())

    async def fetch(p: Provider) -> list[Track]:
        if kind not in p.capabilities:
            return []
        try:
            return await asyncio.wait_for(p.search(query, limit, kind), 15)
        except Exception:  # noqa: BLE001 - isolate optional providers
            notice(f"{p.name} unavailable", True)
            return []

    groups = await asyncio.gather(*(fetch(p) for p in pool))
    unique = {t.id: t for group in groups for t in group}
    q = query.casefold()
    return sorted(
        unique.values(),
        key=lambda t: (
            t.title.casefold() != q,
            t.artist.casefold() != q,
            t.title.casefold(),
            t.artist.casefold(),
        ),
    )[:limit]
