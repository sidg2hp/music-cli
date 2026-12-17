import json as js
import os
import shutil

import typer

from .config import settings
from .ui import notice


def doctor(json: bool = False):
    """Inspect media dependencies and settings without exposing secrets."""
    result = {name: bool(shutil.which(name)) for name in ("mpv", "ffmpeg", "ffprobe")}
    result["Jamendo client ID"] = bool(os.getenv("JAMENDO_CLIENT_ID"))
    try:
        result["Archive enabled"] = settings().search.archive
        result["Audius enabled"] = settings().search.audius
        result["YouTube Music enabled"] = settings().search.experimental
        result["JavaScript runtime (deno or node)"] = bool(
            shutil.which("deno") or shutil.which("node")
        )
        result["configuration"] = True
    except (ValueError, OSError):
        result["configuration"] = False
    if json:
        typer.echo(js.dumps(result))
    else:
        for name, ok in result.items():
            notice(f"{name}: {'available' if ok else 'missing or invalid'}")
        if not result["Jamendo client ID"]:
            notice("Jamendo is optional. Set JAMENDO_CLIENT_ID to enable it.")
        if not result["mpv"]:
            notice("Install mpv for playback. FFmpeg provides conversion and inspection.")
    if not result["configuration"]:
        raise typer.Exit(1)
