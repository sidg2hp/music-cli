import base64

import httpx
import mutagen
from mutagen.flac import FLAC, Picture
from mutagen.id3 import APIC
from mutagen.mp4 import MP4, MP4Cover

from .config import settings
from .ui import notice


def fetch(url):
    if not url.startswith("https://"):
        return None
    with httpx.stream("GET", url, timeout=6) as response:
        response.raise_for_status()
        data = bytearray()
        for chunk in response.iter_bytes(65536):
            data.extend(chunk)
            if len(data) > 5_000_000:
                return None
    if not data.startswith((b"\xff\xd8", b"\x89PNG")):
        return None
    return bytes(data)


def cover(url):
    from .cache import cached

    data = cached(url, lambda: fetch(url))
    if not data:
        return None
    pic = Picture()
    pic.type = 3
    pic.mime = "image/jpeg" if data.startswith(b"\xff") else "image/png"
    pic.data = bytes(data)
    return pic


def tag(path, t):
    cfg = settings().download
    try:
        audio = mutagen.File(path, easy=True)
        if audio is None:
            return
        if cfg.embed_metadata:
            fields = {
                "title": t.title,
                "artist": t.artist,
                "album": t.album,
                "albumartist": t.artist,
                "tracknumber": t.number,
                "discnumber": t.disc,
                "date": t.year,
                "genre": t.genre,
                "website": t.link,
            }
            for key, value in fields.items():
                if value:
                    try:
                        audio[key] = [str(value)]
                    except (KeyError, TypeError, ValueError):
                        continue
            audio.save()
        if cfg.embed_artwork and (pic := cover(t.artwork)):
            file = mutagen.File(path)
            if isinstance(file, FLAC):
                file.add_picture(pic)
            elif isinstance(file, MP4):
                file["covr"] = [
                    MP4Cover(
                        pic.data,
                        imageformat=MP4Cover.FORMAT_PNG
                        if pic.mime == "image/png"
                        else MP4Cover.FORMAT_JPEG,
                    )
                ]
            elif hasattr(file.tags, "add"):
                file.tags.add(APIC(mime=pic.mime, type=3, data=pic.data))
            else:
                file["metadata_block_picture"] = [base64.b64encode(pic.write()).decode()]
            file.save()
    except (httpx.HTTPError, mutagen.MutagenError, OSError, ValueError, TypeError, KeyError):
        notice("Some tags or artwork could not be embedded.", True)
