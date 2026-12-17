import sys

from prompt_toolkit.application import create_app_session
from prompt_toolkit.input import create_pipe_input
from prompt_toolkit.output import DummyOutput

from music_cli.picker import pick


def test_keyboard(monkeypatch):
    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
        pipe.send_text("\x1b[B\r")
        assert pick("Select", [1, 2], ["First", "Second"]) == 2


def test_controls(monkeypatch):
    from queue import Queue
    from types import SimpleNamespace

    from music_cli.controls import control
    from music_cli.models import Media, Track

    monkeypatch.setattr(sys.stdin, "isatty", lambda: True)
    monkeypatch.setattr(sys.stdout, "isatty", lambda: True)
    calls = []
    ipc = SimpleNamespace(events=Queue(), send=lambda *args: calls.append(args))
    player = SimpleNamespace(ipc=ipc, proc=SimpleNamespace(poll=lambda: None))
    with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
        pipe.send_text(" mq")
        assert control(player, Track("test", "Title"), Media("mp3", "file")) == "quit"
    assert ("cycle", "pause") in calls and ("cycle", "mute") in calls
