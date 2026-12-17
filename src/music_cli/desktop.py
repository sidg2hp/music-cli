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
