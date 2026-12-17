import asyncio

from .errors import MusicError
from .models import Media, Track
from .providers import Registry


def options(sources: Registry, t: Track) -> list[Media]:
    p = sources.source(t.id)
    formats = asyncio.run(p.formats(t, download=True)) if "download" in p.capabilities else []
    if not formats:
        raise MusicError("Download unavailable: " + (t.link or t.title))
    return formats


def transfer(t, m, path):
    import shutil

    import httpx

    from .audio import probe

    if t.id.startswith("local:"):
        shutil.copyfile(m.url, path)
    else:
        if not m.url.startswith("https://"):
            raise MusicError("Expected an HTTPS download.")
        with (
            httpx.stream("GET", m.url, follow_redirects=True, timeout=30) as response,
            path.open("wb") as f,
        ):
            response.raise_for_status()
            if not str(response.url).startswith("https://"):
                raise MusicError("Insecure redirect.")
            from rich.progress import (
                BarColumn,
                DownloadColumn,
                Progress,
                TimeRemainingColumn,
                TransferSpeedColumn,
            )

            from .ui import errors

            with Progress(
                BarColumn(),
                DownloadColumn(),
                TransferSpeedColumn(),
                TimeRemainingColumn(),
                console=errors,
                disable=not errors.is_terminal,
            ) as progress:
                job = progress.add_task(
                    "Download", total=int(response.headers.get("content-length", 0)) or None
                )
                for chunk in response.iter_bytes(65536):
                    f.write(chunk)
                    progress.advance(job, len(chunk))
        if probe(path).codec == "unknown":
            raise MusicError("Cannot verify audio. Check ffprobe and provider.")
    if not path.stat().st_size:
        raise MusicError("Empty audio file.")


def save(t, m, dest, fmt="original", bitrate=""):
    import os
    import tempfile
    from pathlib import Path

    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        return "skipped"
    with tempfile.TemporaryDirectory(dir=dest.parent) as work:
        raw = Path(work) / "source.part"
        transfer(t, m, raw)
        from .convert import convert

        raw = convert(raw, fmt, bitrate)
        try:
            os.link(raw, dest)
        except FileExistsError:
            return "skipped"
    return "saved"
