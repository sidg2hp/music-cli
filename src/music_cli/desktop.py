"""Desktop features are optional and never load an unconfigured plugin."""

import os
import sys
from pathlib import Path

from .errors import MusicError


def desktop_args():
    plugin = os.environ.get("MUSIC_MPRIS_PLUGIN")
    if sys.platform.startswith("linux") and plugin:
        path = Path(plugin).expanduser()
        if not path.is_absolute() or not path.is_file() or path.suffix != ".so":
            raise MusicError("MUSIC_MPRIS_PLUGIN must point to a trusted absolute .so file.")
        return ["--script=" + str(path)]
    if sys.platform in {"darwin", "win32"}:
        return ["--input-media-keys=yes"]
    return []


def announce(t):
    import shutil
    import subprocess

    from .config import settings
    from .storage import private

    if private.get() or not settings().playback.notifications:
        return
    args: list[str] = []
    message = " · ".join(filter(None, [t.artist, t.title]))[:300]
    if sys.platform.startswith("linux") and shutil.which("notify-send"):
        args = ["notify-send", "--", "music-cli", message]
    elif sys.platform == "darwin":
        args = [
            "osascript",
            "-e",
            "on run argv",
            "-e",
            'display notification (item 1 of argv) with title "music-cli"',
            "-e",
            "end run",
            "--",
            message,
        ]
    else:
        return
    try:
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass
