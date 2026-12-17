import asyncio
import json as js
import sys
from dataclasses import asdict
from importlib.metadata import version
from typing import Annotated

import typer

from .albums import listing, release
from .cache import cache
from .config import config, settings
from .discovery import registry, results
from .doctor import doctor
from .downloads import download
from .errors import report
from .picker import pick
from .playback import run_queue
from .storage import favorites, history, private, resume
from .ui import notice, plain
from .video import video as video_command

app = typer.Typer(no_args_is_help=False, pretty_exceptions_enable=False)


def show_version(value: bool):
    if value:
        typer.echo(version("music-cli"))
        raise typer.Exit()


app.command()(config)
app.command()(cache)
app.command()(history)
app.command()(favorites)
app.command()(resume)
app.command()(doctor)
app.command()(download)
app.command()(video_command)


@app.callback(invoke_without_command=True)
def root(
    ctx: typer.Context,
    no_color: bool = False,
    version_flag: bool = typer.Option(False, "--version", callback=show_version, is_eager=True),
):
    """Search and play music. Use music "song name" for quick playback."""
    if no_color:
        plain()
    if ctx.invoked_subcommand is None:
        play()


@app.command()
def play(
    query: Annotated[str, typer.Argument()] = "",
    video: bool = False,
    shuffle: bool = False,
    repeat: str = "off",
    quality: str = "",
):
    """Pick a song or local file."""
    if video:
        return video_command(query or typer.prompt("Video"))
    rows = asyncio.run(
        results(registry(), query or typer.prompt("Search"), limit=settings().search.limit)
    )
    t = pick("Select recording", rows, [f"{i}   {r.label()}" for i, r in enumerate(rows, 1)])
    run_queue(registry(), [t], quality or settings().playback.quality, repeat, shuffle)


@app.command()
def search(
    query: str,
    source: str = "",
    limit: int = typer.Option(0, min=0, max=100),
    json: bool = False,
    kind: str = "track",
):
    """List matching recordings."""
    rows = asyncio.run(
        results(registry(), query, kind, source, limit or settings().search.limit)
    )
    if json:
        typer.echo(js.dumps([asdict(t) for t in rows], ensure_ascii=False))
    elif not rows:
        notice("No results. Configure search.directories or JAMENDO_CLIENT_ID.")
    else:
        for t in rows:
            notice(t.label() + "  " + t.id + " " + t.link)


@app.command()
def info(key: str):
    """Show the recording associated with a result ID."""
    item = asyncio.run(registry().source(key).get(key))
    typer.echo(js.dumps(asdict(item), ensure_ascii=False, indent=2))


@app.command()
def album(
    query: str,
    shuffle: bool = False,
    repeat: str = "off",
    quality: str = "",
    list_only: bool = False,
):
    """Browse a release in disc order."""
    item = release(registry(), query)
    notice(item.label() + " " + item.link)
    notice(listing(item))
    if not list_only:
        run_queue(
            registry(), item.tracks, quality or settings().playback.quality, repeat, shuffle
        )


def main():
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    names = {c.name or c.callback.__name__ for c in app.registered_commands if c.callback}
    if args and not args[0].startswith("-") and args[0] not in names:
        args.insert(0, "play")
    if "--private" in args:
        private.set(True)
        args.remove("--private")
    debug = "--debug" in args
    if debug:
        args.remove("--debug")
    try:
        app(args=args)
    except Exception as exc:  # noqa: BLE001 - sanitize errors at CLI boundary
        report(exc, debug)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
