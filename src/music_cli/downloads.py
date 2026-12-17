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
        if fmt != "original" or not t.id.startswith("local:"):
            from .metadata import tag

            tag(raw, t)
        try:
            os.link(raw, dest)
        except FileExistsError:
            return "skipped"
    return "saved"


def export(t, m, fmt, bitrate, output, allow):
    import re
    import sys
    from pathlib import Path

    import typer

    from .audio import describe
    from .convert import ENCODERS
    from .filenames import target
    from .ui import notice

    if fmt == "ask":
        from .picker import pick

        choices = ["original", *ENCODERS]
        fmt = pick(
            "Output format",
            choices,
            [
                x.upper()
                + (
                    " · lossy source warning"
                    if x in {"wav", "alac", "flac"} and not m.lossless
                    else ""
                )
                for x in choices
            ],
        )
    if fmt != "original" and fmt not in ENCODERS:
        raise MusicError("Choose original, " + ", ".join(ENCODERS))
    if bitrate and not re.fullmatch("[1-9][0-9]*k", bitrate):
        raise MusicError("Use a bitrate such as 192k.")
    if bitrate and fmt in {"original", "flac", "alac", "wav"}:
        raise MusicError("Bitrate requires a lossy output format.")
    if t.license_url:
        notice(t.link + " · " + t.license_url)
    notice(f"{t.title} · {describe(m, t.duration)} → {fmt}")
    if not m.lossless and (
        fmt in {"flac", "alac", "wav"} or (bitrate and int(bitrate[:-1]) > m.kbps)
    ):
        notice("Lossy or unknown source. Conversion cannot restore discarded audio.", True)
        if not allow and (
            not sys.stdin.isatty() or not typer.confirm("Convert anyway?", default=False)
        ):
            raise MusicError("Use --allow-lossy-conversion to confirm.")
    ext = (
        Path(m.url).suffix[1:]
        if t.id.startswith("local:")
        else {"vorbis": "ogg"}.get(m.codec, m.codec)
    )
    if fmt != "original":
        ext = "m4a" if fmt in {"aac", "alac"} else fmt
    dest = target(output, t, ext)
    status = save(t, m, dest, fmt, bitrate)
    notice(f"{status}: {dest}")
    return status


def download(
    query: str,
    format: str = "",
    bitrate: str = "",
    quality: str = "",
    output: str = "",
    allow_lossy_conversion: bool = False,
    album: bool = False,
    retry: bool = False,
):
    """Export eligible audio. Formats: ask, original, flac, mp3, wav, aac, alac, m4a, opus, ogg."""
    from .audio import choose
    from .config import settings
    from .discovery import registry, results
    from .picker import pick

    cfg = settings()
    sources = registry()
    if album:
        import sys

        import typer

        from .albums import listing, release
        from .ui import notice

        item = release(sources, query)
        notice(listing(item))
        notice(
            f"Export {len(item.tracks)} tracks as {format or cfg.download.format}. Unavailable downloads will be skipped."
        )
        if sys.stdin.isatty() and not typer.confirm("Download album?"):
            return
        counts = {"saved": 0, "skipped": 0, "failed": 0}
        for track in item.tracks:
            for attempt in range(1 + int(retry)):
                try:
                    m = choose(
                        options(sources, track), quality or cfg.playback.quality, track.duration
                    )
                    status = export(
                        track,
                        m,
                        format or cfg.download.format,
                        bitrate,
                        output or cfg.download.directory,
                        allow_lossy_conversion,
                    )
                    counts[status] += 1
                    break
                except MusicError as exc:
                    notice(str(exc), True)
                    counts["skipped"] += 1
                    break
                except Exception:
                    if attempt == int(retry):
                        notice("Failed: " + track.title, True)
                        counts["failed"] += 1
        notice(" · ".join(f"{key}: {count}" for key, count in counts.items()))
        if counts["failed"]:
            raise typer.Exit(1)
        return
    rows = asyncio.run(results(sources, query))
    t = pick("Download", rows, [r.label() for r in rows])
    m = choose(options(sources, t), quality or cfg.playback.quality, t.duration)
    export(
        t,
        m,
        format or cfg.download.format,
        bitrate,
        output or cfg.download.directory,
        allow_lossy_conversion,
    )
