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


def test_mpv_accepts_presets(monkeypatch):
    import shutil

    from music_cli.equalizer import PRESETS, curve

    if not shutil.which("mpv"):
        pytest.skip("requires mpv")
    monkeypatch.setenv("MUSIC_NULL_AUDIO", "1")
    with Player(35) as player:
        player.ipc.send("loadfile", "av://lavfi:sine=frequency=440:duration=30", "replace")
        while player.ipc.events.get(timeout=5).get("event") != "file-loaded":
            assert player.proc.poll() is None
        for i, graph in enumerate([*PRESETS.values(), curve(5, -3, 1), ""], 10):
            player.ipc.send("af", "set", graph, request_id=i)
            while True:
                event = player.ipc.events.get(timeout=5)
                if event.get("request_id") == i:
                    assert event["error"] == "success", graph
                    break
