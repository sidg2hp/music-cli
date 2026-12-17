import os
from pathlib import Path

from platformdirs import PlatformDirs


def folder(kind: str) -> Path:
    override = os.getenv("MUSIC_HOME")
    root = (
        Path(override) / kind
        if override
        else Path(getattr(PlatformDirs("music-cli", appauthor=False), "user_" + kind + "_dir"))
    )
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root
