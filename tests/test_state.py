from music_cli.state import State


def test_pause():
    s = State()
    s.update({"event": "file-loaded"})
    assert s.status == "Playing"
    s.update({"event": "property-change", "name": "pause", "data": True})
    assert s.status == "Paused"
    s.update({"event": "end-file", "reason": "error"})
    assert s.outcome == "error"
