"""Account-free Creative Commons music from the Internet Archive netlabels collection."""

import asyncio
import re
from pathlib import PurePosixPath
from urllib.parse import quote

import httpx

from .models import Album, Media, Track
from .providers import MusicError, Provider

BASE = "https://archive.org"
CODECS = {".flac": "flac", ".mp3": "mp3", ".ogg": "vorbis", ".opus": "opus", ".wav": "wav"}


def release(uid: str, data: dict):
    meta = data.get("metadata", {})
    collections = meta.get("collection", [])
    license = str(meta.get("licenseurl", ""))
    if (
        data.get("is_dark")
        or meta.get("access-restricted-item")
        or "netlabels" not in collections
        or not re.fullmatch(
            r"https?://creativecommons\.org/(licenses/by(?:-[a-z]+)*|publicdomain/(?:zero|mark))/[0-9.]+/?",
            license,
        )
    ):
        raise MusicError("No supported Creative Commons release.")
    link = f"{BASE}/details/{uid}"
    artist = meta.get("creator", "")
    if isinstance(artist, list):
        artist = ", ".join(artist)
    album = Album(
        "archive:" + uid,
        meta["title"],
        artist,
        year=str(meta.get("date", ""))[:4],
        link=link,
        license_url=license,
    )
    files = [
        f
        for f in data.get("files", [])
        if not f.get("private")
        and PurePosixPath(f["name"]).suffix.lower() in CODECS
        and ".." not in PurePosixPath(f["name"]).parts
    ]
    formats: dict[str, list[Media]] = {}
    for f in files:
        if f.get("source") != "original":
            continue
        name = f["name"]
        key = "archive:" + uid + ":" + quote(name, safe="")
        duration = str(f.get("length") or "0")
        track = str(f.get("track") or "").split("/")[0]
        t = Track(
            key,
            str(f.get("title") or PurePosixPath(name).stem),
            artist,
            album.title,
            album.year,
            number=int(track) if track.isdigit() else 0,
            duration=int(float(duration)) if re.fullmatch(r"\d+(\.\d+)?", duration) else 0,
            link=link,
            license_url=license,
        )
        album.tracks.append(t)
        variants = [f] + [v for v in files if v.get("original") == name]
        formats[key] = [
            Media(
                CODECS[PurePosixPath(v["name"]).suffix.lower()],
                f"{BASE}/download/{uid}/" + quote(v["name"]),
                kbps=round(int(v["size"]) * 8 / 1000 / t.duration)
                if t.duration and str(v.get("size")).isdigit()
                else 0,
                estimated=True,
            )
            for v in variants
        ]
    album.tracks.sort(key=lambda t: t.number)
    return album, formats


class Archive(Provider):
    name = "archive"
    capabilities = frozenset(["track", "album", "play", "download"])

    def __init__(self):
        self.releases: dict[str, tuple] = {}

    async def load(self, uid):
        if uid in self.releases:
            return self.releases[uid]
        if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_.-]*", uid):
            raise MusicError("Invalid archive ID.")
        async with httpx.AsyncClient(follow_redirects=True, timeout=9) as client:
            r = await client.get(f"{BASE}/metadata/{uid}")
            r.raise_for_status()
            item = release(uid, r.json())
            if len(self.releases) >= 12:
                self.releases.pop(next(iter(self.releases)))
            self.releases[uid] = item
            return item

    async def get(self, key):
        album, _ = await self.load(key.split(":")[1])
        if key == album.id:
            return album
        for t in album.tracks:
            if t.id == key:
                return t
        raise MusicError("Track no longer available.")

    async def formats(self, t, download=False):
        _, choices = await self.load(t.id.split(":")[1])
        return choices.get(t.id, [])

    async def search(self, query, limit, kind):
        words = re.findall(r"\w+", query.casefold())[:10]
        if not words:
            return []
        expr = " AND ".join(f'"{word}"' for word in words)
        params = {
            "q": f"collection:netlabels AND mediatype:audio AND licenseurl:* AND (title:({expr}) OR creator:({expr}))",
            "output": "json",
            "fl[]": "identifier",
            "rows": "6",
        }
        async with httpx.AsyncClient(timeout=8) as client:
            r = await client.get(BASE + "/advancedsearch.php", params=params)
            r.raise_for_status()
            ids = [d["identifier"] for d in r.json()["response"]["docs"]]
        if kind == "track" and len(ids) < 6:
            params["q"] = (
                f"collection:netlabels AND mediatype:audio AND licenseurl:* AND description:({expr})"
            )
            async with httpx.AsyncClient(timeout=5) as client:
                r = await client.get(BASE + "/advancedsearch.php", params=params)
                if r.is_success:
                    ids.extend(
                        d["identifier"]
                        for d in r.json()["response"]["docs"]
                        if d["identifier"] not in ids
                    )
            ids = ids[:6]
        found = await asyncio.gather(*(self.load(uid) for uid in ids), return_exceptions=True)
        rows = []
        for entry in found:
            if isinstance(entry, BaseException):
                continue
            album, _ = entry
            if not album.tracks:
                continue
            for t in [album] if kind == "album" else album.tracks:
                if all(w in t.label().casefold() for w in words):
                    rows.append(t)
        return rows[:limit]
