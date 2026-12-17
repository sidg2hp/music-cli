import logging

from .paths import folder
from .ui import notice


class MusicError(Exception):
    """A safe, user-facing error message."""


def report(exc: Exception, debug: bool):
    kind = type(exc).__name__
    if debug:
        logging.basicConfig(filename=folder("state") / "debug.log", level=logging.WARNING)
        logging.getLogger(__name__).warning("Command failed (%s)", kind)
    notice(
        str(exc)
        if isinstance(exc, MusicError)
        else f"{kind}: check your settings, media path or provider with music doctor.",
        True,
    )
