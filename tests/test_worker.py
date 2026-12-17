import pytest

from music_cli.errors import MusicError
from music_cli.worker import launch


def test_worker_rejects_empty_queue():
    with pytest.raises(MusicError, match="Empty queue"):
        launch([], "best", "off", False)


def test_missing_player():
    from music_cli.remote import request

    with pytest.raises(MusicError, match="background player"):
        request("now")


def test_background_commands(monkeypatch):
    from typer.testing import CliRunner

    from music_cli.__main__ import app

    sent = []
    monkeypatch.setattr("music_cli.commands.request", lambda *args: sent.append(args))
    runner = CliRunner()
    for action in ("pause", "toggle", "stop", "previous", "unpause", "next"):
        assert runner.invoke(app, [action]).exit_code == 0
        assert sent[-1] == (action,)
    assert runner.invoke(app, ["volume", "99"]).exit_code == 0
    assert sent[-1] == ("volume", 99)
    assert runner.invoke(app, ["volume", "150"]).exit_code == 2


def test_worker_lifecycle(tmp_path, monkeypatch):
    import json
    import shutil
    import subprocess
    import sys
    import time
    import wave

    from music_cli.remote import request

    if not shutil.which("mpv"):
        pytest.skip("requires mpv")
    monkeypatch.setenv("MUSIC_NULL_AUDIO", "1")
    song = tmp_path / "background.wav"
    with wave.open(str(song), "wb") as f:
        f.setparams((1, 2, 8000, 0, "NONE", ""))
        f.writeframes(bytes(16000 * 45))

    def cli(*args):
        return subprocess.run(
            [sys.executable, "-m", "music_cli", *args],
            check=True,
            capture_output=True,
            timeout=30,
        )

    cli(str(song), "--background", "--private")
    try:
        request("sleep", 30)
        assert 0 < request("now")["sleep_seconds"] <= 30
        request("sleep", 0)
        assert request("now")["sleep_seconds"] is None
        cli("pause")
        status = json.loads(cli("now", "--json").stdout)
        assert status["title"] == "background" and status["status"] == "Paused"
        cli("volume", "32")
        cli("unpause")
        status = request("now")
        assert status["volume"] == 32
    finally:
        cli("stop")
    for _ in range(80):
        if not (tmp_path / "state/player/endpoint.json").exists():
            break
        time.sleep(0.05)
    with pytest.raises(MusicError):
        request("now")
    assert not list(tmp_path.rglob("*.sqlite"))


def test_timer(monkeypatch):
    import typer

    from music_cli.commands import sleep_timer
    from music_cli.remote import Service
    from music_cli.state import State

    events = []
    monkeypatch.setattr("music_cli.commands.request", lambda *a: events.append(a))
    sleep_timer("30m")
    sleep_timer("off")
    assert events == [("sleep", 1800), ("sleep", 0)]
    with pytest.raises(typer.BadParameter):
        sleep_timer("25h")
    service = object.__new__(Service)
    service.start_limit = None
    service.deadline = 0
    state = State()
    service.poll(state, None, None)
    assert state.outcome == "quit"
