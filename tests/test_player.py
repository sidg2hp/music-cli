import pytest

from music_cli.player import MusicError, Player


def test_missing(monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(MusicError):
        Player(50)


def test_ipc(monkeypatch):
    import shutil
    import time

    if not shutil.which("mpv"):
        pytest.skip("mpv missing")
    monkeypatch.setenv("MUSIC_NULL_AUDIO", "1")
    with Player(45) as p:
        p.ipc.send("get_property", "volume", request_id=7)
        end = time.monotonic() + 4
        while time.monotonic() < end:
            event = p.ipc.events.get(timeout=4)
            if event.get("request_id") == 7:
                assert event["data"] == 45
                break
        else:
            pytest.fail("No IPC response")
    assert p.proc.poll() is not None
