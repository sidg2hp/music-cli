import queue
import sys
import time

from prompt_toolkit.application import Application
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl

from .state import State
from .view import render


def command(key, state, send):
    if key in ("left", "right", "s-left", "s-right") and state.values.get("seekable"):
        send(
            "seek",
            (-1 if key.endswith("left") else 1) * (30 if key.startswith("s-") else 5),
            "relative+exact",
        )
    if key == "m":
        send("cycle", "mute")
    if key in ("up", "down"):
        value = (state.values.get("volume") or 0) + (5 if key == "up" else -5)
        send("set_property", "volume", min(100, max(0, value)))
    if key == "h":
        state.help = not state.help
    if key == "escape":
        state.outcome = "back"
    if key == " ":
        send("cycle", "pause")
    if key in ("q", "c-c"):
        state.outcome = "quit"


def control(player, t, m):
    state = State()
    ipc = player.ipc
    for i, name in enumerate(
        ("time-pos", "duration", "pause", "volume", "mute", "paused-for-cache", "seekable")
    ):
        ipc.send("observe_property", i, name)

    def pump():
        while not state.outcome:
            try:
                state.update(ipc.events.get_nowait())
            except queue.Empty:
                break
        if player.proc.poll() is not None:
            state.outcome = "quit"

    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        while not state.outcome:
            pump()
            time.sleep(0.05)
        return state.outcome
    keys = KeyBindings()

    def handle(event):
        command(event.key_sequence[0].key, state, ipc.send)

    for key in (
        "h",
        "escape",
        "up",
        "down",
        "m",
        " ",
        "q",
        "c-c",
        "left",
        "right",
        "s-left",
        "s-right",
    ):
        keys.add(key)(handle)

    def refresh(app):
        pump()
        if state.outcome and not app.is_done:
            app.exit()

    def draw():
        return render(t, m, state) + (
            "\n← → seek 5s · Shift 30s · ↑ ↓ volume · m mute\nEsc back · h close help"
            if state.help
            else "\nSpace pause   h help   q quit"
        )

    app: Application[None] = Application(
        layout=Layout(Window(FormattedTextControl(draw), height=5)),
        key_bindings=keys,
        before_render=refresh,
        refresh_interval=0.2,
    )
    app.run()
    return state.outcome
