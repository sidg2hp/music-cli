import sys

from prompt_toolkit.key_binding import KeyBindings

from .errors import MusicError


def pick[T](title: str, items: list[T], labels: list[str]) -> T:
    if not items:
        raise MusicError(
            "No results. Set search.directories or configure an online provider. See music doctor."
        )
    if len(items) == 1:
        return items[0]
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise MusicError("Multiple results. Select an exact ID with music search --json.")
    from prompt_toolkit.application import Application
    from prompt_toolkit.layout import Layout
    from prompt_toolkit.layout.containers import HSplit, Window
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.widgets import Frame, RadioList

    menu = RadioList(list(enumerate(labels, 1)), select_on_focus=True)
    kb = KeyBindings()

    @kb.add("enter", eager=True)
    def choose(event):
        event.app.exit(result=menu.current_value)

    @kb.add("escape")
    @kb.add("q")
    @kb.add("c-c")
    def cancel(event):
        event.app.exit()

    for digit in "123456789"[: len(items)]:

        @kb.add(digit)
        def direct(event):
            event.app.exit(result=int(event.data))

    layout = Layout(
        HSplit(
            [
                Frame(menu, title=title),
                Window(
                    FormattedTextControl(
                        "↑↓ / PgUp PgDn   Enter select   1–9 quick pick   Esc back"
                    ),
                    height=1,
                ),
            ]
        )
    )
    index: int | None = Application(
        layout=layout, key_bindings=kb, full_screen=False, erase_when_done=True
    ).run()
    if not index:
        raise KeyboardInterrupt
    return items[index - 1]
