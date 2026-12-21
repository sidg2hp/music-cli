import asyncio
import json as js
import sys
from dataclasses import asdict
from importlib.metadata import version
from typing import Annotated

import typer

from .albums import listing, release
from .audio import queue_quality
from .cache import cache
from .commands import register, start
from .config import config, settings
from .discovery import registry, results
from .doctor import doctor
from .downloads import download
from .equalizer import eq
from .errors import report
from .lyrics import lyrics
from .picker import pick
from .playback import run_queue
from .playlists import app as playlists
from .recommend import artist, mix, radio, similar
from .storage import favorites, history, private, resume, stats
from .timing import mark, measure
from .ui import notice, plain
from .video import video as video_command

app = typer.Typer(no_args_is_help=False, pretty_exceptions_enable=False)


@app.command()
def providers(json: bool = False):
    """List enabled providers and their supported operations."""
    data = {name: sorted(p.capabilities) for name, p in registry().items()}
    if json:
        typer.echo(js.dumps(data))
    else:
        for name, capabilities in data.items():
            notice(f"{name:16} " + ", ".join(capabilities))


def show_version(value: bool):
    if value:
        typer.echo(version("music-cli"))
        raise typer.Exit()


app.add_typer(playlists, name="playlist")
app.command()(artist)
app.command()(similar)
app.command()(radio)
app.command()(mix)
app.command()(lyrics)
register(app)
app.command()(config)
app.command()(eq)
app.command()(cache)
app.command()(history)
app.command()(stats)
app.command()(favorites)
app.command()(resume)
app.command()(doctor)
app.command()(download)
app.command()(video_command)


@app.callback(invoke_without_command=True)
def root(
    ctx: typer.Context,
    no_color: Annotated[bool, typer.Option("--no-color")] = False,
    version_flag: bool = typer.Option(False, "--version", callback=show_version, is_eager=True),
):
    """Search and play music. Use music "song name" for quick playback.\n\n    Use --private to skip history or --debug for diagnostic logs.\n"""
    if no_color or (
        ctx.invoked_subcommand not in {"config", "doctor"} and not settings().colors
    ):
        plain()
    if ctx.invoked_subcommand is None:
        play()


@app.command()
def play(
    query: Annotated[str, typer.Argument()] = "",
    video: bool = False,
    background: bool = False,
    first: Annotated[
        bool,
        typer.Option("--first", help="Play the top match without opening the result picker."),
    ] = False,
    source: str = "",
    shuffle: bool = False,
    repeat: str = "off",
    quality: str = "",
    timings: Annotated[
        bool,
        typer.Option("--timings", help="Print elapsed foreground startup times to stderr."),
    ] = False,
):
    """Pick a song or local file."""
    if timings and (video or background):
        raise typer.BadParameter("--timings requires foreground audio playback.")
    if video and background:
        raise typer.BadParameter("Background mode supports audio only.")
    if video:
        return video_command(query or typer.prompt("Video"), source=source)
    sources = registry()
    query = query or typer.prompt("Search")
    from .models import Album

    while True:
        with measure(timings):
            rows = asyncio.run(
                results(sources, query, source=source, limit=settings().search.limit)
            )
            mark("lookup")
            t = (
                rows[0]
                if first and rows
                else pick("Select recording", rows, [r.label() for r in rows])
            )
            if isinstance(t, Album):
                return album(t.id, shuffle, repeat, quality, background=background)
            if background:
                return start(sources, [t], quality, repeat, shuffle)
            action = run_queue(
                sources, [t], quality or settings().playback.quality, repeat, shuffle
            )
        if action != "back" or not sys.stdin.isatty():
            break
        query = typer.prompt("Search")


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
        notice("No matches. Try another title or check music doctor.")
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
    background: bool = False,
    source: str = "",
    first: bool = False,
    from_track: bool = False,
):
    """Play an entire release in order, by album name or from a song."""
    sources = registry()
    item = release(sources, query, source=source, first=first, from_track=from_track)
    quality = quality or queue_quality()
    if list_only or background or not (sys.stdin.isatty() and sys.stdout.isatty()):
        notice(item.label() + " " + item.link)
        notice(listing(item))
    if background and not list_only:
        return start(sources, item.tracks, quality, repeat, shuffle)
    if not list_only:
        run_queue(sources, item.tracks, quality, repeat, shuffle)


@app.command()
def tui(
    query: Annotated[str, typer.Argument()] = "",
    playlist: str = "",
    album_mode: Annotated[bool, typer.Option("--album")] = False,
    source: str = "",
    quality: str = "",
):
    """Open the full-screen player for a song, album or saved playlist."""
    from .playlists import play as play_list
    from .screen import full

    if playlist and (album_mode or query or source):
        raise typer.BadParameter("Use --playlist NAME on its own.")
    token = full.set(True)
    try:
        if playlist:
            return play_list(playlist, quality=quality)
        if album_mode:
            return album(query or typer.prompt("Album"), quality=quality, source=source)
        return play(query, source=source, quality=quality)
    finally:
        full.reset(token)


def main():
    if sys.platform == "win32":
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
    args = sys.argv[1:]
    flags = [f for f in ("--private", "--debug", "--no-color") if f in args]
    args = [a for a in args if a not in flags]
    names = {c.name or c.callback.__name__ for c in app.registered_commands if c.callback}
    names.update(group.name for group in app.registered_groups if group.name)
    if args and not args[0].startswith("-") and args[0] not in names:
        args.insert(0, "play")
    args = flags + args
    if "--private" in args:
        private.set(True)
        args.remove("--private")
    debug = "--debug" in args
    if debug:
        args.remove("--debug")
    try:
        app(args=args)
    except Exception as exc:  # noqa: BLE001 - sanitize errors at CLI boundary
        if "--json" in args:
            from .errors import MusicError

            typer.echo(
                js.dumps(
                    {
                        "error": type(exc).__name__,
                        "message": str(exc)
                        if isinstance(exc, MusicError)
                        else "Check input and provider settings.",
                    }
                ),
                err=True,
            )
        else:
            report(exc, debug)
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
