"""YouTube Music search and playback of available public recordings."""

import asyncio

from .models import Album, Track
from .providers import Provider


class YouTube(Provider):
    name = "ytmusic"
    capabilities = frozenset(["track", "album", "video", "play"])

    def __init__(self):
        from ytmusicapi import YTMusic

        self.client = YTMusic()

    def parse(self, r, kind):
        album = kind == "album"
        key = r.get("browseId" if album else "videoId")
        if not key:
            return None
        artist = ", ".join(a["name"] for a in r.get("artists") or [] if a.get("name"))
        covers = r.get("thumbnails") or []
        link = "https://music.youtube.com/" + ("browse/" if album else "watch?v=") + key
        cls = Album if album else Track
        return cls(
            f"ytmusic:{kind}:{key}",
            r["title"],
            artist,
            (r.get("album") or {}).get("name", ""),
            str(r.get("year") or ""),
            number=r.get("trackNumber") or 0,
            link=link,
            duration=int(r.get("duration_seconds") or r.get("lengthSeconds") or 0),
            artwork=covers[-1].get("url", "") if covers else "",
            kind=kind,
        )

    async def search(self, query, limit, kind):
        rows = await asyncio.to_thread(
            self.client.search,
            query,
            filter="songs" if kind == "track" else kind + "s",
            limit=limit,
        )
        return [t for r in rows if (t := self.parse(r, kind))][:limit]

    async def get(self, key):
        _, kind, uid = key.split(":", 2)
        if kind == "album":
            row = await asyncio.to_thread(self.client.get_album, uid)
            album = self.parse({**row, "browseId": uid}, kind)
            album.tracks = [t for r in row["tracks"] if (t := self.parse(r, "track"))]
            return album
        data = await asyncio.to_thread(self.client.get_song, uid)
        row = data["videoDetails"]
        return self.parse({**row, "artists": [{"name": row.get("author", "")}]}, kind)

    async def formats(self, t, download=False):
        if download or t.kind == "album":
            return []
        from .streams import resolve, variants

        rows = await asyncio.to_thread(resolve, t.id.rsplit(":", 1)[1])
        return variants(rows, t.kind == "video")
