import queue
import sys
import time

from prompt_toolkit.application import Application
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout, Window
from prompt_toolkit.layout.controls import FormattedTextControl

from .errors import MusicError
from .queueing import ListeningRequest, active, browse
from .screen import PALETTES, frame, full, theme
from .state import State
from .storage import checkpoint, record
from .timing import mark
from .view import render


def command(key, state, send):
    if key in ("left", "right", "s-left", "s-right") and state.values.get("seekable"):
        send(
            "seek",
            (-1 if key.endswith("left") else 1) * (30 if key.startswith("s-") else 5),
            "relative+exact",
        )
    if key == "E":
        state.outcome = "eq"
    if key == "e":
        from .equalizer import cycle

        cycle(state, send, active.get())
    if key == "m":
        send("cycle", "mute")
    if key in ("up", "down"):
        value = (state.values.get("volume") or 0) + (5 if key == "up" else -5)
        send("set_property", "volume", min(100, max(0, value)))
    if key in ("n", "p", "a", "c-i"):
        state.outcome = {"n": "next", "p": "previous", "a": "add", "c-i": "queue"}[key]
    if key == "r" and (q := active.get()):
        q.repeat = {"off": "track", "track": "queue", "queue": "off", "radio": "off"}[q.repeat]
    if key == "s" and (q := active.get()):
        q.shuffle()
    if key == "v" and state.values.get("video-available"):
        send("cycle", "video")
    if key == "d":
        state.outcome = "download"
    if key in ("h", "?"):
        state.help = not state.help
    if key == "escape":
        state.outcome = "back"
    if key == " ":
        send("cycle", "pause")
    if key in ("q", "c-c"):
        state.outcome = "quit"


PIPE_START_TIMEOUT = 20.0


def control(player, t, m, *, pipe=False):
    state = State({"video-available": t.kind == "video" or bool(m.height)})
    ipc = player.ipc
    for i, name in enumerate(
        ("time-pos", "duration", "pause", "volume", "mute", "paused-for-cache", "seekable")
    ):
        ipc.send("observe_property", i, name)

    from .config import settings
    from .equalizer import graph

    session = active.get()
    pending: ListeningRequest | None = None
    preset = (session.equalizer if session else "") or settings().playback.equalizer
    state.values["eq"] = preset
    if preset != "flat":
        ipc.send("af", "set", graph(preset))
    start = session.position if session else 0
    last = time.monotonic()
    deadline = last + PIPE_START_TIMEOUT if pipe else None

    def save():
        if session and state.loaded:
            session.position = (
                0
                if state.outcome in {"finished", "jump"}
                else state.values.get("time-pos") or 0
            )
            if state.values.get("volume") is not None:
                session.volume = int(state.values["volume"])
            checkpoint(session)

    from .remote import service

    server = service.get()

    def pump():
        nonlocal last, start, deadline, pending
        while not state.outcome:
            try:
                event = ipc.events.get_nowait()
                was_started = state.started
                state.update(event)
                if state.started and not was_started:
                    mark("playing")
                if state.outcome == "error":
                    from .ui import notice

                    notice(
                        "mpv: " + state.values.get("failure", "could not play this stream"),
                        True,
                    )
                if event.get("event") == "file-loaded":
                    from .desktop import announce

                    announce(t)
            except queue.Empty:
                break
        if pending and session and not state.outcome and not pending.worker.is_alive():
            pending.apply(session, state)
            pending = None
            state.values["message_until"] = time.monotonic() + 4
        if time.monotonic() >= state.values.get("message_until", float("inf")):
            state.values.pop("message", None)
        if deadline is not None and not state.outcome:
            if state.started:
                deadline = None
            elif state.values.get("pause"):
                deadline = time.monotonic() + PIPE_START_TIMEOUT
            elif time.monotonic() >= deadline:
                from .ui import notice

                notice("Timed out waiting for piped audio.", True)
                state.outcome = "error"
        if server and not state.outcome:
            server.poll(state, t, ipc.send)
        if state.loaded and start and state.values.get("seekable") is True:
            ipc.send("seek", start, "absolute+exact")
            start = 0
        if time.monotonic() - last >= 10:
            save()
            last = time.monotonic()
        if player.proc.poll() is not None:
            state.outcome = "quit"

    def finish():
        if state.outcome == "error" and not state.started:
            return "error"
        save()
        if state.loaded:
            record(t, state.values.get("time-pos") or 0)
        if state.outcome == "error" and t.id.startswith("ytmusic:track:"):
            raise MusicError("Stream interrupted after playback started.")
        return state.outcome

    if not (sys.stdin.isatty() and sys.stdout.isatty()):
        from .worker import runtime

        while not state.outcome:
            pump()
            if (
                server
                and server.startup
                and state.loaded
                and (not pipe or state.started)
                and not state.outcome
            ):
                (runtime() / server.startup).touch()
                server.startup = None
                server.start_limit = None
            time.sleep(0.05)
        return finish()
    lyrics_enabled = session.lyrics_enabled if session else None
    if lyrics_enabled is None:
        lyrics_enabled = settings().playback.auto_lyrics
    if lyrics_enabled and t.id.startswith(("ytmusic:", "audius:", "jamendo:", "archive:")):
        from .lyrics import toggle as show_lyrics
        from .storage import private

        if not private.get():
            show_lyrics(t, state)
    if full.get():
        from .art import load_cover

        state.values["theme"] = theme()
        state.values["ascii"] = settings().interface.ascii
        if (
            not state.values["ascii"]
            and settings().interface.artwork
            and state.values["theme"] != "mono"
        ):
            load_cover(t, state)
    keys = KeyBindings()

    def handle(event):
        nonlocal pending
        key = event.key_sequence[0].key
        if key in ("A", "M") and session and not pending:
            pending = ListeningRequest(t, album=key == "A")
            state.values.pop("message_until", None)
            state.values["message"] = "Loading album…" if key == "A" else "Building mix…"
            return
        if event.key_sequence[0].key == "x" and full.get():
            from .spectrum import toggle

            toggle(t, state)
        if event.key_sequence[0].key == "l":
            from .lyrics import toggle

            toggle(t, state)
            if session and not t.id.startswith("local:"):
                session.lyrics_enabled = "lyrics" in state.values
        if event.key_sequence[0].key == "f":
            from .storage import favorite

            state.values["favorite"] = favorite(t)
        command(event.key_sequence[0].key, state, ipc.send)

    for key in (
        "e",
        "E",
        "A",
        "M",
        "x",
        "l",
        "f",
        "v",
        "d",
        "s",
        "r",
        "n",
        "p",
        "a",
        "c-i",
        "h",
        "?",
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
        q = active.get()
        if full.get():
            size = app.output.get_size()
            return frame(t, m, state, q, size.columns, size.rows)
        if state.values.get("lyrics") and not state.help:
            return render(t, m, state, q, max(1, app.output.get_size().columns - 1))
        return (
            render(t, m, state)
            + (" · " + state.values["message"] if state.values.get("message") else "")
            + state.values.get("favorite", "")
            + f"  EQ {state.values['eq']}"
            + (f"   {q.index + 1}/{len(q.tracks)} · repeat {q.repeat}" if q else "")
            + (
                "\n← → seek 5s · Shift 30s · ↑ ↓ volume · e cycle · E pick EQ\nA album · M mix · a add · m mute · v video · d export · r repeat · s shuffle"
                if state.help
                else "\nSpace pause · n/p skip · e EQ · A album · M mix · l lyrics · h help · q quit"
            )
        )

    app: Application[None] = Application(
        layout=Layout(
            Window(
                FormattedTextControl(draw, show_cursor=False),
                height=None if full.get() else 6,
                style=PALETTES[state.values["theme"]][0] if full.get() else "",
            )
        ),
        full_screen=full.get(),
        erase_when_done=True,
        key_bindings=keys,
        before_render=refresh,
        refresh_interval=0.1 if full.get() else 0.2,
    )
    while True:
        app.run()
        q = active.get()
        if state.outcome == "eq":
            from .equalizer import CHOICES, apply, label
            from .picker import pick

            try:
                preset = pick("Equalizer", CHOICES, [label(name) for name in CHOICES])
                apply(preset, state, ipc.send, q)
            except (KeyboardInterrupt, EOFError):
                pass
            state.outcome = ""
            continue
        if state.outcome == "download":
            from .downloads import download

            try:
                download(t.id, format="ask")
            except MusicError as exc:
                state.values["favorite"] = " · " + str(exc)
            except KeyboardInterrupt:
                pass
            state.outcome = ""
            continue
        if not q or state.outcome not in {"add", "queue"}:
            break
        try:
            result = browse(q, state.outcome)
        except (KeyboardInterrupt, MusicError, EOFError):
            result = "continue"
        state.outcome = "" if result == "continue" else result
        if state.outcome:
            break
    return finish()
