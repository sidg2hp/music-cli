"""Read the public Spotify embed's ordered metadata. No preview URLs are used."""

import json
import re
from urllib.parse import urlsplit

import httpx

from .errors import MusicError
from .matching import normalize
from .models import Album


def identifier(url, kind):
    parts = urlsplit(url)
    if parts.scheme == "https" and parts.hostname == "open.spotify.com":
        match = re.fullmatch(
            r"/(?:intl-[a-zA-Z-]+/)?" + kind + r"/([A-Za-z0-9]{22})/?", parts.path
        )
        if match:
            return match[1]
    raise MusicError(f"Use a public Spotify {kind} URL.")


async def collection(url, kind):
    key = identifier(url, kind)
    async with httpx.AsyncClient(timeout=12) as client:
        page = await client.get(f"https://open.spotify.com/embed/{kind}/{key}")
    script = re.search(r'<script[^>]*id="__NEXT_DATA__"[^>]*>(.*?)</script>', page.text, re.S)
    try:
        if not script or page.status_code != 200:
            raise ValueError
        data = json.loads(script[1])["props"]["pageProps"]["state"]["data"]["entity"]
        if (
            data["uri"] != f"spotify:{kind}:{key}"
            or not isinstance(data["trackList"], list)
            or not data["trackList"]
        ):
            raise ValueError
        return data
    except (TypeError, ValueError, KeyError):
        raise MusicError(
            f"Spotify {kind} unavailable or empty. Check that it is public."
        ) from None


async def release(provider, url):
    entity = await collection(url, "album")
    artist, title = entity.get("subtitle"), entity.get("title")
    if not artist or not title:
        raise MusicError("Missing Spotify album credits.")
    hits = await provider.search(f"{artist} {title}", 10, "album")
    for hit in hits:
        if normalize(hit.artist) == normalize(artist) and normalize(hit.title) == normalize(
            title
        ):
            album = await provider.get(hit.id)
            if isinstance(album, Album) and album.tracks:
                return album
    # Alternate editions are often only discoverable from a song result.
    first = entity["trackList"][0]
    album = await provider.edition(artist, title, first.get("title", ""))
    if (
        album
        and album.tracks
        and normalize(album.artist) == normalize(artist)
        and normalize(album.title) == normalize(title)
    ):
        return album
    raise MusicError(f"No matching YouTube Music edition of {artist} - {title}.")
