import json
import shutil
import subprocess
from pathlib import Path

from .models import Media


def probe(path: Path) -> Media:
    fallback = Media("unknown", str(path))
    if not shutil.which("ffprobe"):
        return fallback
    try:
        info = subprocess.run(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path.resolve())],
            capture_output=True,
            check=True,
            timeout=10,
        )
        streams = json.loads(info.stdout)["streams"]
        video: dict = next(
            (
                s
                for s in streams
                if s["codec_type"] == "video"
                and not s.get("disposition", {}).get("attached_pic")
            ),
            {},
        )
        a: dict = next((s for s in streams if s["codec_type"] == "audio"), {})
        return Media(
            a.get("codec_name", "unknown"),
            str(path),
            int(a.get("bit_rate") or 0) // 1000,
            int(a.get("sample_rate") or 0),
            int(a.get("bits_per_raw_sample") or a.get("bits_per_sample") or 0),
            int(a.get("channels") or 0),
            int(video.get("height") or 0),
        )
    except (OSError, ValueError, subprocess.SubprocessError, KeyError):
        return fallback


def select(formats: list[Media], quality: str) -> Media:
    from .errors import MusicError

    if not formats:
        raise MusicError("No audio streams available.")
    if quality in {"ask", "best"}:
        return formats[0]
    if quality == "lossless":
        for m in formats:
            if m.lossless:
                return m
    lossy = [m for m in formats if not m.lossless]
    if quality == "high" and lossy:
        return lossy[0]
    if quality in {"medium", "low"}:
        known = [m for m in lossy if m.kbps]
        if known:
            return min(known, key=lambda m: abs(m.kbps - (128 if quality == "medium" else 64)))
    for m in formats:
        if m.kbps and not m.estimated and quality == f"{m.kbps}k":
            return m
    raise MusicError("Requested quality unavailable. Try --quality best or ask.")


def describe(m: Media, duration: int = 0) -> str:
    return " · ".join(
        filter(
            None,
            [
                m.codec.upper(),
                f"{'~' if m.estimated else ''}{m.kbps} kbps" if m.kbps else "",
                f"{m.rate} Hz" if m.rate else "",
                f"{m.bits} bit" if m.bits else "",
                f"{m.height}p" if m.height else "",
                "lossless encoding" if m.lossless else "",
                f"~{m.kbps * duration / 8000:.1f} MB" if duration and m.kbps else "",
            ],
        )
    )


def choose(formats: list[Media], quality: str, duration: int) -> Media:
    from .picker import pick

    if quality == "ask" and len(formats) > 1:
        return pick(
            "Audio quality",
            formats,
            [
                ("Best available · " if i == 0 else "") + describe(m, duration)
                for i, m in enumerate(formats)
            ],
        )
    return select(formats, quality)


def queue_quality():
    from .config import settings

    preference = settings().playback.quality
    return "best" if preference == "ask" else preference
