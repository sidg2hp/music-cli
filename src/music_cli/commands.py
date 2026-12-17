import json as js
from typing import Annotated

import typer

from .config import settings
from .errors import MusicError
from .remote import request
from .ui import notice
from .worker import launch


def start(sources, tracks, quality, repeat, shuffle):
    if any(
        t.kind != "track" or "play" not in sources.source(t.id).capabilities for t in tracks
    ):
        raise MusicError("Choose a directly playable audio recording for background playback.")
    pid = launch(tracks, quality or settings().playback.quality, repeat, shuffle)
    notice(f"Background player started (PID {pid}). Use music now or music stop.")


def now(json: bool = False):
    """Show the current background recording."""
    r = request("now")
    if json:
        typer.echo(js.dumps(r))
    else:
        notice(
            f"{r['status']} · {r['title']} · {r['artist']} · {int(r['position'])}s · volume {r['volume']}"
        )


def volume(level: Annotated[int, typer.Argument(min=0, max=100)]):
    """Set the background player volume from 0 to 100."""
    request("volume", level)


def register(app):
    app.command()(now)
    app.command(name="sleep")(sleep_timer)
    app.command()(volume)

    def make(action):
        def execute():
            request(action)

        return execute

    for name in ("pause", "unpause", "toggle", "next", "previous", "stop"):
        app.command(name=name, help=f"Background player · {name}.")(make(name))


def sleep_timer(duration: str):
    """Stop after 30m, 2h or 45s. Use off to cancel."""
    import re

    if duration == "off":
        seconds = 0
    elif match := re.fullmatch(r"([1-9][0-9]{0,4})([smh])", duration):
        seconds = int(match[1]) * {"s": 1, "m": 60, "h": 3600}[match[2]]
        if seconds > 86400:
            raise typer.BadParameter("Maximum duration is 24 hours.")
    else:
        raise typer.BadParameter("Use 30m, 2h, 45s or off.")
    request("sleep", seconds)
    notice("Sleep timer cancelled." if not seconds else f"Stopping playback in {duration}.")
