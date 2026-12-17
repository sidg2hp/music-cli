import os

from rich.console import Console
from rich.text import Text

console = Console()
errors = Console(stderr=True)


def plain():
    os.environ["NO_COLOR"] = "1"
    console.no_color = errors.no_color = True


def notice(message: str, error=False):
    output = errors if error else console
    output.print(Text(message, style="red" if error else "cyan"))
