"""Read-only Subsonic integration for a user-configured server."""

import hashlib
import os
import secrets
from urllib.parse import urlencode, urlsplit

import httpx

from .errors import MusicError
from .models import Album, Media, Track
from .providers import Provider


def recording(row, album=False):
    cls = Album if album else Track
    key = str(row["id"])
    if not key or ":" in key:
        raise MusicError("Invalid Subsonic recording ID.")
    return cls(
        "subsonic:" + ("album:" if album else "") + key,
        row["name" if album else "title"],
        artist=row.get("artist") or "",
        album=row.get("album") or "",
        year=str(row.get("year") or ""),
        genre=row.get("genre") or "",
        duration=int(row.get("duration") or 0),
        number=int(row.get("track") or 0),
        disc=int(row.get("discNumber") or 1),
    )


class Subsonic(Provider):
    name = "subsonic"
    capabilities = frozenset({"track", "album", "play"})

    def __init__(self):
        self.base = os.getenv("SUBSONIC_URL", "").rstrip("/")
        self.user = os.getenv("SUBSONIC_USER", "")
        self.password = os.getenv("SUBSONIC_PASSWORD", "")
        try:
            url = urlsplit(self.base)
            valid = (
                url.scheme == "https"
                and url.hostname
                and url.username is None
                and not url.query
                and not url.fragment
                and "\\" not in self.base
            )
        except ValueError:
            valid = False
        if not valid or not self.user or not self.password:
            raise MusicError("Set an HTTPS SUBSONIC_URL, SUBSONIC_USER and SUBSONIC_PASSWORD.")

    def url(self, endpoint, **params):
        salt = secrets.token_hex(16)
        # Subsonic 1.13 token authentication requires this digest on the wire.
        token = hashlib.md5((self.password + salt).encode()).hexdigest()
        query = urlencode(
            dict(u=self.user, t=token, s=salt, c="music-cli", v="1.16.1", f="json", **params)
        )
        return f"{self.base}/rest/{endpoint}.view?{query}"

    async def request(self, endpoint, **params):
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(self.url(endpoint, **params))
            response.raise_for_status()
            data = response.json()["subsonic-response"]
        if data.get("status") != "ok":
            raise MusicError("Subsonic request failed. Check credentials and library access.")
        return data

    async def search(self, query, limit, kind):
        album = kind == "album"
        response = await self.request(
            "search3",
            query=query,
            artistCount=0,
            albumCount=limit if album else 0,
            songCount=0 if album else limit,
        )
        rows = response["searchResult3"].get("album" if album else "song") or []
        return [recording(row, album) for row in rows if not row.get("isVideo")][:limit]

    async def song(self, key):
        raw = key.removeprefix("subsonic:")
        if not raw or ":" in raw:
            raise MusicError("Invalid Subsonic song ID.")
        row = (await self.request("getSong", id=raw))["song"]
        if str(row["id"]) != raw or row.get("isVideo"):
            raise MusicError("Subsonic song unavailable.")
        return row

    async def get(self, key):
        if key.startswith("subsonic:album:"):
            row = (await self.request("getAlbum", id=key.split(":", 2)[2]))["album"]
            album = recording(row, True)
            if not isinstance(album, Album) or album.id != key:
                raise MusicError("Subsonic album unavailable.")
            album.tracks = [recording(t) for t in row.get("song", []) if not t.get("isVideo")]
            album.tracks.sort(key=lambda t: (t.disc, t.number))
            return album
        return recording(await self.song(key))

    async def formats(self, t, download=False):
        if download or t.kind != "track":
            return []
        row = await self.song(t.id)
        codec = (row.get("suffix") or "unknown").lower()
        return [
            Media(
                codec,
                self.url("stream", id=row["id"], format="raw"),
                kbps=int(row.get("bitRate") or 0),
                estimated=True,
            )
        ]
