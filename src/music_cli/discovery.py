import asyncio
import os
from pathlib import Path

from .archive import Archive
from .config import settings
from .errors import MusicError
from .jamendo import Jamendo
from .local import Local
from .matching import preference
from .models import Track
from .providers import BUILTINS, Provider, Registry
from .ui import notice
from .youtube import YouTube


def registry():
    cfg = settings().search
    sources = Registry()
    sources.add(Local(cfg.directories))
    if cfg.subsonic:
        from .subsonic import Subsonic

        try:
            sources.add(Subsonic())
        except MusicError as exc:
            notice(str(exc), True)
    if cfg.audius:
        from .audius import Audius

        sources.add(Audius())
    if cfg.archive:
        sources.add(Archive())
    if token := os.getenv("JAMENDO_CLIENT_ID"):
        sources.add(Jamendo(token))
    if cfg.experimental:
        sources.add(YouTube())
    if cfg.plugins:
        from .plugins import register

        register(sources, cfg.plugins)
    return sources


async def results(
    sources: Registry, query: str, kind="track", source="", limit=15
) -> list[Track]:
    if query.startswith(("https://", "http://")):
        from .links import shared

        return [await shared(sources, query, kind, source)]
    prefix, sep, _ = query.partition(":")
    if sep and (prefix in sources or prefix in BUILTINS):
        if source and source != query.partition(":")[0]:
            raise MusicError("Recording ID conflicts with --source.")
        item = await sources.source(query).get(query)
        if item.id.partition(":")[0] != prefix:
            raise MusicError("Provider returned an unrelated recording.")
        return [item]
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
            rows = await asyncio.wait_for(p.search(query, limit, kind), 15)
            valid = [
                t
                for t in rows
                if isinstance(t, Track)
                and isinstance(t.id, str)
                and t.id.startswith(p.name + ":")
                and t.id != p.name + ":"
                and isinstance(t.title, str)
                and t.title.strip()
                and isinstance(t.artist, str)
            ][:limit]
            if kind == "track" and isinstance(p, YouTube):
                return await p.expand_title(query, valid, limit)
            return valid
        except Exception:  # noqa: BLE001 - isolate optional providers
            notice(f"{p.name} unavailable", True)
            return []

    groups = await asyncio.gather(*(fetch(p) for p in pool))
    unique = {t.id: t for group in groups for t in group}
    q = query.casefold()
    # Keep service relevance within music results. Alphabetical order promotes covers.
    order = {key: index for index, key in enumerate(unique)}
    return sorted(
        unique.values(),
        key=lambda t: (
            0 if t.id.startswith("local:") else 1 if t.id.startswith("ytmusic:") else 2,
            preference(q, t) if t.id.startswith("ytmusic:") and kind == "track" else (),
            order[t.id] if t.id.startswith("ytmusic:") else 0,
            t.title.casefold() != q,
            t.artist.casefold() != q,
            t.title.casefold(),
            t.artist.casefold(),
        ),
    )[:limit]
