"""Translate public share links to recording IDs without account access."""

import re
from html.parser import HTMLParser
from urllib.parse import parse_qs, urlsplit

import httpx

from .errors import MusicError
from .matching import normalize


class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.values: dict[str, str] = {}

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            props = dict(attrs)
            name = props.get("name") or props.get("property")
            if name and props.get("content"):
                self.values.setdefault(name, props["content"])


async def spotify(provider, key):
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get("https://open.spotify.com/track/" + key)
    meta = Metadata()
    if response.status_code == 200:
        meta.feed(response.text)
    title = meta.values.get("og:title")
    artist = meta.values.get("music:musician_description")
    if not title or not artist:
        raise MusicError("Spotify track metadata unavailable. Search by artist and title.")
    rows = await provider.search(artist + " " + title, 10, "track")
    description = meta.values.get("og:description", "").split(" · ")
    if len(description) >= 3 and normalize(description[0]) == normalize(artist):
        album = normalize(description[1])
        rows = sorted(rows, key=lambda t: normalize(t.album) != album)
    for item in rows:
        if normalize(item.artist) == normalize(artist) and normalize(item.title) == normalize(
            title
        ):
            return item
    raise MusicError(
        f"No matching YouTube Music recording for {artist} - {title}. Search by name."
    )


async def shared(sources, query, kind, source):
    if source and source != "ytmusic":
        raise MusicError("Share links require --source ytmusic.")
    url = urlsplit(query)
    host = url.hostname
    if host == "open.spotify.com":
        if "/album/" in url.path and kind in {"album", "track"}:
            from .spotify import release

            return await release(sources.source("ytmusic"), query)
        match = re.fullmatch(r"/(?:intl-[a-zA-Z-]+/)?track/([A-Za-z0-9]{22})/?", url.path)
        if not match or kind != "track":
            raise MusicError("Use a public Spotify track URL.")
        return await spotify(sources.source("ytmusic"), match[1])
    ident = ""
    if host == "youtu.be":
        ident = url.path.strip("/")
    elif (
        host in {"youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com"}
        and url.path == "/watch"
    ):
        ident = parse_qs(url.query).get("v", [""])[0]
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", ident) or kind not in {"track", "video"}:
        raise MusicError("Expected a YouTube watch link or public Spotify track URL.")
    return await sources.source("ytmusic").get(f"ytmusic:{kind}:{ident}")
