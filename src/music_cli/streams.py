"""Resolve ephemeral public streams only when the selected recording is played."""

import json
import re
import subprocess
import sys

from .errors import MusicError
from .models import Media


def resolve(video_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise MusicError("Invalid YouTube recording ID.")
    try:
        result = subprocess.run(
            [
                sys.executable,
                "-m",
                "yt_dlp",
                "--ignore-config",
                "--no-playlist",
                "--js-runtimes",
                "node",
                "--socket-timeout",
                "10",
                "--retries",
                "1",
                "--dump-single-json",
                "https://www.youtube.com/watch?v=" + video_id,
            ],
            capture_output=True,
            check=True,
            timeout=45,
        )
        data = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise MusicError(
            "Public stream unavailable. Check music doctor or try another release."
        ) from None
    if data.get("id") != video_id or data.get("is_live"):
        raise MusicError("Expected a public recording.")
    return data.get("formats") or []


def variants(rows, video=False):
    found = []
    for row in reversed(rows):
        if (
            row.get("has_drm")
            or row.get("protocol") != "https"
            or not (row.get("url") or "").startswith("https://")
            or row.get("acodec") in (None, "none", "unknown")
            or (row.get("vcodec") != "none") != video
        ):
            continue
        codec = row["acodec"].split(".")[0]
        found.append(
            Media(
                "aac" if codec == "mp4a" else codec,
                row["url"],
                kbps=round(row.get("abr") or 0),
                rate=int(row.get("asr") or 0),
                channels=int(row.get("audio_channels") or 0),
                height=int(row.get("height") or 0) if video else 0,
                estimated=True,
                user_agent=(row.get("http_headers") or {}).get("User-Agent", ""),
            )
        )
    if not found:
        raise MusicError(
            "No compatible public stream. Try another release or check music doctor."
        )
    return found
