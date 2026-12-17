import re
import shutil
import subprocess

from .audio import probe
from .errors import MusicError

ENCODERS = {
    "mp3": "libmp3lame",
    "flac": "flac",
    "alac": "alac",
    "aac": "aac",
    "m4a": "aac",
    "opus": "libopus",
    "ogg": "libvorbis",
    "wav": "pcm_s24le",
}


def convert(src, fmt, bitrate):
    if fmt == "original":
        return src
    if fmt not in ENCODERS or not shutil.which("ffmpeg"):
        raise MusicError("Check format and FFmpeg installation.")
    if bitrate and not re.fullmatch("[1-9][0-9]*k", bitrate):
        raise MusicError("Expected bitrate like 192k.")
    out = src.with_suffix("." + ("m4a" if fmt in {"aac", "alac"} else fmt))
    args = [
        "ffmpeg",
        "-nostdin",
        "-loglevel",
        "error",
        "-i",
        str(src),
        "-map",
        "0:a:0",
        "-c:a",
        ENCODERS[fmt],
    ]
    if bitrate and fmt not in {"flac", "alac", "wav"}:
        args.extend(["-b:a", bitrate])
    if (
        subprocess.run([*args, str(out)], capture_output=True).returncode
        or probe(out).codec == "unknown"
    ):
        raise MusicError(f"Encoding failed. Check {ENCODERS[fmt]} support and ffprobe.")
    return out
