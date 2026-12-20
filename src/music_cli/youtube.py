"""YouTube Music search and playback of available public recordings."""

import asyncio
import re

from .errors import MusicError
from .matching import normalize
from .models import Album, Track
from .providers import Provider


class YouTube(Provider):
    name = "ytmusic"
    capabilities = frozenset(["track", "album", "video", "play"])

    def __init__(self):
        from ytmusicapi import YTMusic

        self.client = YTMusic()

    def parse(self, r, kind):
        is_album = kind == "album"
        key = r.get("browseId" if is_album else "videoId")
        if not key or r.get("isAvailable") is False:
            return None
        artist = ", ".join(a["name"] for a in r.get("artists") or [] if a.get("name"))
        covers = r.get("thumbnails") or []
        album = r.get("album") or ""
        album_id = ""
        if isinstance(album, dict):
            if key_id := album.get("id"):
                album_id = f"ytmusic:album:{key_id}"
            album = album.get("name", "")
        link = "https://music.youtube.com/" + ("browse/" if is_album else "watch?v=") + key
        cls = Album if is_album else Track
        return cls(
            f"ytmusic:{kind}:{key}",
            r["title"],
            artist,
            album,
            str(r.get("year") or ""),
            album_id=album_id,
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

    async def expand_title(self, query: str, tracks: list[Track], limit: int):
        """Include independent releases when several artists share the same title."""
        title = normalize(query)
        if not title or limit < 3:
            return tracks
        exact = [t for t in tracks if normalize(t.title) == title]
        artists = {normalize(t.artist) for t in exact if t.artist}
        if len(artists) < 2:
            return tracks
        ids = {t.id for t in tracks}
        additions = []
        try:
            extra = await asyncio.wait_for(self.search(f"{query} indie", 10, "track"), 3)
            for t in extra:
                artist = normalize(t.artist)
                if (
                    t.id in ids
                    or not artist
                    or artist in artists
                    or normalize(t.title) != title
                ):
                    continue
                additions.append(t)
                ids.add(t.id)
                artists.add(artist)
                if len(additions) == 2:
                    break
        except Exception:  # Keep the main results if the optional lookup fails.
            additions = []
        others = [t for t in tracks if normalize(t.title) != title]
        return (exact[:2] + additions + exact[2:] + others)[:limit]

    async def radio_tracks(self, seed: Track, limit: int) -> list[Track]:
        """Use the provider's song radio, keeping its order and excluding videos."""
        uid = seed.id.removeprefix("ytmusic:track:")
        playlist = await asyncio.to_thread(
            self.client.get_watch_playlist, videoId=uid, radio=True, limit=limit + 1
        )
        rows = playlist.get("tracks")
        if not isinstance(rows, list) or not rows or rows[0].get("videoId") != uid:
            return []
        seen = {uid}
        tracks = []
        for row in rows[1:]:
            try:
                key = row.get("videoId")
                if (
                    not isinstance(key, str)
                    or key in seen
                    or not re.fullmatch(r"[A-Za-z0-9_-]{11}", key)
                    or row.get("videoType") not in (None, "MUSIC_VIDEO_TYPE_ATV")
                ):
                    continue
                track = self.parse(row, "track")
                if not track or not track.title.strip():
                    continue
                length = row.get("length") or ""
                if not track.duration and re.fullmatch(
                    r"(?:[0-9]+:)?[0-9]+:[0-5][0-9]", length
                ):
                    for n in length.split(":"):
                        track.duration = track.duration * 60 + int(n)
                tracks.append(track)
                seen.add(key)
                if len(tracks) == limit:
                    break
            except (KeyError, TypeError, AttributeError, ValueError):
                continue
        return tracks

    async def release_id(self, seed: Track) -> str:
        if seed.album_id.startswith("ytmusic:album:"):
            return seed.album_id
        uid = seed.id.removeprefix("ytmusic:track:")
        data = await asyncio.to_thread(self.client.get_watch_playlist, videoId=uid, limit=1)
        rows = data.get("tracks")
        if isinstance(rows, list) and rows and rows[0].get("videoId") == uid:
            album = rows[0].get("album")
            if isinstance(album, dict) and album.get("id"):
                return "ytmusic:album:" + album["id"]
        raise MusicError("No album linked to this recording. Try music album with a title.")

    async def edition(self, artist, title, song):
        rows = await asyncio.to_thread(
            self.client.search, f"{artist} {song}", filter="songs", limit=10
        )
        for row in rows:
            album = row.get("album")
            if (
                isinstance(album, dict)
                and album.get("id")
                and normalize(album.get("name") or "") == normalize(title)
            ):
                return await self.get("ytmusic:album:" + album["id"])
        return None

    async def get(self, key):
        _, _, spec = key.partition(":")
        kind, _, uid = spec.partition(":")
        if kind not in self.capabilities.intersection({"track", "album", "video"}) or not uid:
            raise MusicError("Use a YouTube Music ID returned by music search.")
        if kind == "album":
            row = await asyncio.to_thread(self.client.get_album, uid)
            album = self.parse({**row, "browseId": uid}, kind)
            if not album:
                raise MusicError("Album unavailable.")
            for entry in row["tracks"]:
                if t := self.parse(entry, "track"):
                    t.album = album.title
                    t.album_id = album.id
                    t.artist = t.artist or album.artist
                    t.artwork = t.artwork or album.artwork
                    t.year = t.year or album.year
                    album.tracks.append(t)
            return album
        data = await asyncio.to_thread(self.client.get_song, uid)
        row = data.get("videoDetails") or {}
        if row.get("videoId") != uid or not row.get("title"):
            raise MusicError("YouTube recording unavailable. Try a different release.")
        return self.parse({**row, "artists": [{"name": row.get("author", "")}]}, kind)

    async def formats(self, t, download=False):
        if download or t.kind == "album":
            return []
        from .streams import resolve, variants
        from .ui import console, notice

        uid = t.id.rsplit(":", 1)[1]
        if console.is_terminal:
            with console.status("Resolving audio…"):
                rows = await asyncio.to_thread(resolve, uid)
        else:
            notice("Resolving YouTube Music stream for " + t.label())
            rows = await asyncio.to_thread(resolve, uid)
        return variants(rows, t.kind == "video")
