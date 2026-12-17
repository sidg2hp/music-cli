"""Read user-supplied lyrics beside local audio files."""

from pathlib import Path

import typer

from .errors import MusicError
from .local import AUDIO


def sidecar(path: Path):
    for suffix in (".lrc", ".txt"):
        file = path.with_suffix(suffix)
        if file.is_file() and not file.is_symlink():
            if file.stat().st_size > 1024 * 1024:
                raise MusicError("Lyrics file exceeds 1 MiB.")
            try:
                return file.read_text("utf-8-sig")
            except UnicodeError:
                raise MusicError("Use UTF-8 text for lyrics.") from None
    raise MusicError("Place a matching .lrc or .txt file beside the recording.")


def lyrics(path: Path):
    """Print a local file's matching .lrc or .txt lyrics."""
    path = path.expanduser()
    if not path.is_file() or path.suffix.lower() not in AUDIO:
        raise MusicError("Choose a local audio file.")
    typer.echo(sidecar(path))
