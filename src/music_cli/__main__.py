import sys
from importlib.metadata import version

import typer

from .config import config
from .doctor import doctor
from .errors import report
from .ui import notice, plain

app = typer.Typer(no_args_is_help=False, pretty_exceptions_enable=False)


def show_version(value: bool):
    if value:
        typer.echo(version("music-cli"))
        raise typer.Exit()


app.command()(config)
app.command()(doctor)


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
def play(query: str = ""):
    """Pick a song or local file."""
    notice("Discovery is under development.")


@app.command()
def search(query: str):
    """List matching recordings."""
    play(query)


def main():
    args = sys.argv[1:]
    names = {c.name or c.callback.__name__ for c in app.registered_commands if c.callback}
    if args and not args[0].startswith("-") and args[0] not in names:
        args.insert(0, "play")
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
