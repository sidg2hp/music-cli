import httpx

from .errors import MusicError
from .models import Album, Media, Track
from .providers import Provider


class Jamendo(Provider):
    name = "jamendo"
    capabilities = frozenset(["track", "album", "play", "download"])

    def __init__(self, client_id: str):
        self.client_id = client_id

    async def request(self, endpoint, **params):
        async with httpx.AsyncClient(timeout=10) as client:
            response = await client.get(
                f"https://api.jamendo.com/v3.0/{endpoint}/",
                params={"client_id": self.client_id, "format": "json", **params},
            )
            response.raise_for_status()
            data = response.json()
            if data.get("headers", {}).get("status") == "failed":
                raise MusicError("Jamendo rejected the request. Check credentials and quota.")
            return data["results"]

    def parse(self, row, album=False):
        args = {
            "artist": row.get("artist_name", ""),
            "year": row.get("releasedate", "")[:4],
            "link": row.get("shareurl", ""),
            "artwork": row.get("image", ""),
        }
        if album:
            a = Album("jamendo:album:" + row["id"], row["name"], **args)
            a.tracks = [
                self.parse({**row, **r, "album_name": a.title}) for r in row.get("tracks", [])
            ]
            a.tracks.sort(key=lambda t: t.number)
            return a
        return Track(
            "jamendo:" + row["id"],
            row["name"],
            album=row.get("album_name", ""),
            number=int(row.get("position") or 0),
            duration=int(row.get("duration") or 0),
            **args,
        )

    async def search(self, query, limit, kind):
        rows = await self.request(kind + "s", search=query, limit=limit)
        return [self.parse(r, kind == "album") for r in rows]

    async def get(self, key):
        album = ":album:" in key
        rows = await self.request("albums/tracks" if album else "tracks", id=key.split(":")[-1])
        if not rows:
            raise MusicError("Recording unavailable.")
        return self.parse(rows[0], album)

    async def formats(self, t, download=False):
        result: list[Media] = []
        for fmt, codec, rate in [
            ("flac", "flac", 0),
            ("ogg", "vorbis", 0),
            ("mp32", "mp3", 0),
            ("mp31", "mp3", 96),
        ]:
            rows = await self.request(
                "tracks", id=t.id.split(":")[-1], audioformat=fmt, audiodlformat=fmt
            )
            if not rows or (download and rows[0].get("audiodownload_allowed") is not True):
                return []
            url = rows[0].get("audiodownload" if download else "audio", "")
            if url.startswith("https://") and all(m.url != url for m in result):
                result.append(Media(codec, url, rate))
        return result
