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
