import pytest
from prompt_toolkit.formatted_text import fragment_list_to_text
from prompt_toolkit.utils import get_cwidth

from music_cli.models import Media, Track
from music_cli.queueing import Queue
from music_cli.screen import frame, full
from music_cli.state import State


@pytest.mark.parametrize("width,height", [(18, 5), (38, 10), (62, 17), (100, 30)])
def test_viewport(width, height):
    t = Track("local:1", "青空" * 70 + "\x1b", "Composer", duration=150)
    q = Queue([t] * 60, 30)
    s = State({"volume": 44, "time-pos": 65}, loaded=True)
    for help_open in (False, True):
        s.help = help_open
        text = fragment_list_to_text(frame(t, Media("flac", ""), s, q, width, height))
        assert len(text.split("\n")) == height and "\x1b" not in text
        assert max(map(get_cwidth, text.splitlines())) <= width
        assert "q quit" in text
        if height > 12 and not help_open:
            assert "31/60" in text


def test_tui_scope(monkeypatch):
    from music_cli.__main__ import tui

    seen = []
    monkeypatch.setattr(
        "music_cli.__main__.play", lambda query, **kw: seen.append((query, full.get()))
    )
    tui("Title")
    assert seen == [("Title", True)] and not full.get()


def test_art_layout():
    from music_cli.art import blocks

    assert not blocks(b"corrupt")
    art = blocks(bytes([255, 0, 0]) * 400)
    assert art[0][0] == ("fg:#ff0000 bg:#ff0000", "▀")
    t = Track("local:1", "Title" * 40)
    s = State({"art": art})
    for width in (40, 90):
        text = fragment_list_to_text(frame(t, Media("flac", ""), s, None, width, 22))
        assert ("▀" in text) == (width == 90)
        assert max(map(get_cwidth, text.splitlines())) <= width


def test_real_art(tmp_path):
    import shutil

    from music_cli.art import artwork

    if not shutil.which("ffmpeg"):
        pytest.skip("requires FFmpeg")
    (tmp_path / "cover.png").write_bytes(b"P6\n20 20\n255\n" + bytes([40, 50, 100]) * 400)
    assert len(artwork(Track("local:" + str(tmp_path / "demo.wav"), "Demo"))) == 10


def test_colors(monkeypatch):
    from music_cli.config import config
    from music_cli.screen import theme

    monkeypatch.delenv("NO_COLOR", raising=False)
    config("set", "interface.theme", "paper")
    assert theme() == "paper"
    monkeypatch.setenv("NO_COLOR", "1")
    assert theme() == "mono"


def test_real_spectrum(tmp_path):
    import shutil
    import subprocess

    from music_cli.spectrum import Spectrum

    if not shutil.which("ffmpeg"):
        pytest.skip("requires FFmpeg")
    path = tmp_path / "tone.wav"
    subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=440:duration=1",
            str(path),
        ],
        check=True,
    )
    spectrum = Spectrum(path)
    spectrum.load(0)
    assert len(spectrum.windows[0]) >= 9
    assert spectrum.line(0.2, 20).strip()
    assert len(spectrum.line(0.2, 20)) == 20
    spectrum.windows[0][0] = bytes(48 * 16)
    assert not spectrum.line(0, 20).strip()
    assert spectrum.line(0.2, 20).strip()


def test_equalizer():
    from music_cli.equalizer import PRESETS, cycle

    calls = []
    q = Queue([])
    s = State()
    for name in ("bass-boost", "balanced", "treble-boost", "smooth", "voice", "custom", "flat"):
        cycle(s, lambda *args: calls.append(args), q)
        assert q.equalizer == s.values["eq"] == name
        assert calls[-1] == ("af", "set", PRESETS[name])


def test_continuous_playback(tmp_path, monkeypatch):
    import shutil
    import wave

    from music_cli import playback
    from music_cli.config import config
    from music_cli.storage import database

    if not shutil.which("mpv"):
        pytest.skip("requires mpv")
    monkeypatch.setenv("MUSIC_NULL_AUDIO", "1")
    config("set", "playback.gapless", "true")
    tracks = []
    for i in range(3):
        p = tmp_path / f"{i}.wav"
        with wave.open(str(p), "wb") as w:
            w.setparams((1, 2, 16000, 0, "NONE", ""))
            w.writeframes(bytes(32000 if i != 1 else 320))
        tracks.append(Track("local:" + str(p), str(i)))
    real = playback.Player
    players = []

    def create(*args, **kwargs):
        players.append(real(*args, **kwargs))
        return players[-1]

    monkeypatch.setattr(playback, "Player", create)
    playback.run_queue({}, tracks, "best")
    assert len(players) == 1 and players[0].proc.poll() is not None
    with database() as db:
        assert [r[0] for r in db.execute("select id from play_history order by rowid")] == [
            t.id for t in tracks
        ]


def test_ascii():
    from music_cli.config import Settings

    defaults = Settings()
    assert not defaults.interface.ascii
    assert "ascii" not in defaults.download.model_dump()
    t = Track("local:1", "Demo", duration=120)
    s = State({"ascii": True, "time-pos": 60})
    text = fragment_list_to_text(frame(t, Media("flac", ""), s, Queue([t]), 80, 25))
    assert text.isascii() and "> 01" in text and "#" in text


def test_keyboard(monkeypatch):
    import queue
    import sys
    from types import SimpleNamespace

    from prompt_toolkit.application import create_app_session
    from prompt_toolkit.input import create_pipe_input
    from prompt_toolkit.output import DummyOutput

    from music_cli.controls import control
    from music_cli.equalizer import PRESETS

    monkeypatch.setenv("NO_COLOR", "1")
    for stream in (sys.stdin, sys.stdout):
        monkeypatch.setattr(stream, "isatty", lambda: True)
    calls = []
    ipc = SimpleNamespace(events=queue.Queue(), send=lambda *args: calls.append(args))
    player = SimpleNamespace(ipc=ipc, proc=SimpleNamespace(poll=lambda: None))
    token = full.set(True)
    try:
        with create_pipe_input() as pipe, create_app_session(input=pipe, output=DummyOutput()):
            pipe.send_text("e?xm q")
            assert control(player, Track("test:1", "Demo"), Media("flac", "")) == "quit"
    finally:
        full.reset(token)
    assert ("af", "set", PRESETS["bass-boost"]) in calls
    assert ("cycle", "mute") in calls and ("cycle", "pause") in calls


@pytest.mark.parametrize("width", [18, 42, 80, 115])
def test_lyrics_first_in_both_views(width):
    from music_cli.lyrics import Timeline
    from music_cli.view import render

    t = Track("local:x", "Blue " + "青" * 50, "Artist", duration=210)
    m = Media("opus", "")
    s = State(
        {
            "lyrics": Timeline("[00:01]hello world\n[00:20]next"),
            "volume": 64,
            "eq": "smooth",
            "time-pos": 12,
            "art": [[("", "artwork")]],
        },
        loaded=True,
    )
    q = Queue([t] * 3)
    for text in (
        render(t, m, s, q, width),
        fragment_list_to_text(frame(t, m, s, q, width, 22)).rstrip(),
    ):
        words, controls = text.splitlines()
        assert words.strip().startswith("♪ hello")
        assert "0:12" in controls and "QUEUE" not in text and "artwork" not in text
        assert max(map(get_cwidth, text.splitlines())) <= width
        if width >= 80:
            assert "EQ Smooth" in controls and "64%" in controls and "1/3" in controls
    s.values["time-pos"] = 25
    assert render(t, m, s, q, width).startswith("♪ next")
    s.help = True
    assert "Space" in fragment_list_to_text(frame(t, m, s, q, 110, 30))
