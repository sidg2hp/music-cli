import json as js
import os
import re
import shutil
import subprocess

import typer

from .config import settings
from .ui import notice


def runtime_available():
    for name, minimum in (("deno", (2, 3)), ("node", (22, 0))):
        if exe := shutil.which(name):
            try:
                version = subprocess.run(
                    [exe, "--version"], capture_output=True, text=True, timeout=4, check=True
                ).stdout
            except (OSError, subprocess.SubprocessError):
                continue
            match = re.search(r"(\d+)\.(\d+)", version)
            if match and (int(match[1]), int(match[2])) >= minimum:
                return True
    return False


def audio_test():
    args = ["mpv", "--no-config", "--no-ytdl", "--vid=no", "--no-terminal", "--volume=40"]
    if os.getenv("MUSIC_NULL_AUDIO") == "1":
        args.append("--ao=null")
    try:
        return (
            subprocess.run(
                [*args, "av://lavfi:sine=frequency=440:duration=1"],
                capture_output=True,
                timeout=8,
            ).returncode
            == 0
        )
    except (OSError, subprocess.SubprocessError):
        return False


def doctor(json: bool = False, audio: bool = False):
    """Inspect media tools. Use --audio to play a one-second offline test tone."""
    result = {name: bool(shutil.which(name)) for name in ("mpv", "ffmpeg", "ffprobe")}
    result["Jamendo client ID"] = bool(os.getenv("JAMENDO_CLIENT_ID"))
    try:
        result["Archive enabled"] = settings().search.archive
        result["Audius enabled"] = settings().search.audius
        result["YouTube Music enabled"] = settings().search.experimental
        result["Deno 2.3+ or Node.js 22+"] = runtime_available()
        result["configuration"] = True
    except (ValueError, OSError):
        result["configuration"] = False
    if audio:
        result["mpv audio test"] = audio_test()
    if json:
        typer.echo(js.dumps(result))
    else:
        for name, ok in result.items():
            if name.endswith(" enabled"):
                notice(f"{name.removesuffix(' enabled')}: {'enabled' if ok else 'disabled'}")
            else:
                notice(f"{name}: {'available' if ok else 'missing or invalid'}")
        if not result["Jamendo client ID"]:
            notice("Jamendo is optional. Set JAMENDO_CLIENT_ID to enable it.")
        if not result["mpv"]:
            notice("Install mpv for playback. FFmpeg provides conversion and inspection.")
        if audio:
            notice(
                "mpv finished the local test. Check the output device if you heard no tone."
                if result["mpv audio test"]
                else "Local audio failed. Check sound settings and mpv output."
            )
    if not result["configuration"] or (audio and not result["mpv audio test"]):
        raise typer.Exit(1)
