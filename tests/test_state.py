from music_cli.state import State


def test_pause():
    s = State()
    s.update({"event": "file-loaded"})
    assert s.status == "Playing"
    s.update({"event": "property-change", "name": "pause", "data": True})
    assert s.status == "Paused"
    s.update({"event": "end-file", "reason": "error"})
    assert s.outcome == "error"


def test_duration():
    from music_cli.models import Media, Track
    from music_cli.view import render

    assert "LIVE" in render(Track("x", "X"), Media("unknown", "x"), State())
