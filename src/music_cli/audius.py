"""Public Audius tracks. Never persist a redirected media URL."""

import re

import httpx

from .errors import MusicError
from .models import Media, Track
from .providers import Provider

API = "https://api.audius.co/v1/tracks"
ID = re.compile(r"[A-Za-z0-9_-]{1,64}")


def track(row):
    if not isinstance(row, dict):
        return None
    key = row.get("id")
    title = row.get("title")
    access = row.get("access")
    if (
        not isinstance(key, str)
        or not ID.fullmatch(key)
        or not isinstance(title, str)
        or not title.strip()
        or row.get("is_streamable") is not True
        or row.get("is_stream_gated") is not False
        or row.get("is_delete")
        or row.get("is_unlisted")
        or not isinstance(access, dict)
        or access.get("stream") is not True
    ):
        return None
    user = row.get("user")
    artist = user.get("name") if isinstance(user, dict) else ""
    duration = row.get("duration")
    path = row.get("permalink")
    return Track(
        "audius:" + key,
        title.strip(),
        artist if isinstance(artist, str) else "",
        duration=duration if isinstance(duration, int) and duration > 0 else 0,
        link="https://audius.co" + path
        if isinstance(path, str) and path.startswith("/")
        else "",
        genre=row["genre"] if isinstance(row.get("genre"), str) else "",
    )


class Audius(Provider):
    name = "audius"
    capabilities = frozenset({"track", "play"})

    async def request(self, path, **params):
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"{API}/{path}", params={"app_name": "music-cli", **params}
            )
            response.raise_for_status()
            return response.json()["data"]

    async def search(self, query, limit, kind):
        if kind != "track":
            return []
        rows = await self.request("search", query=query, limit=limit)
        return [t for row in rows if (t := track(row))][:limit]

    async def get(self, key):
        raw = key.removeprefix("audius:")
        if not ID.fullmatch(raw):
            raise MusicError("Invalid Audius ID.")
        result = track(await self.request(raw))
        if not result or result.id != key:
            raise MusicError("Audius track is unavailable for public streaming.")
        return result

    async def formats(self, t, download=False):
        if download:
            return []
        item = await self.get(t.id)
        raw = item.id.split(":")[1]
        return [Media("mp3", f"{API}/{raw}/stream?app_name=music-cli")]
