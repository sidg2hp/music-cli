import hashlib
import time
from typing import Annotated

import typer

from .errors import MusicError
from .paths import folder
from .storage import private


def files():
    return list(folder("cache").glob("*.cache"))


def cached(key, load):
    if private.get():
        return load()
    path = folder("cache") / (hashlib.sha256(key.encode()).hexdigest() + ".cache")
    if path.is_file() and time.time() - path.stat().st_mtime < 3600:
        return path.read_bytes()
    data = load()
    if data:
        path.write_bytes(data)
        total = 0
        for f in sorted(files(), key=lambda f: f.stat().st_mtime, reverse=True):
            total += f.stat().st_size
            if total > 32 * 1024**2:
                f.unlink(missing_ok=True)
    return data


def cache(action: Annotated[str, typer.Argument()] = "info"):
    """Inspect or clear cached artwork."""
    if action == "clear":
        for f in files():
            f.unlink(missing_ok=True)
    elif action != "info":
        raise MusicError("Use cache info or cache clear.")
    typer.echo(f"{len(files())} entries, {sum(f.stat().st_size for f in files())} bytes")
