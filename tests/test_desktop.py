import pytest

from music_cli.desktop import MusicError, desktop_args


def test_linux_plugin(monkeypatch, tmp_path):
    monkeypatch.setattr("sys.platform", "linux")
    monkeypatch.setenv("MUSIC_MPRIS_PLUGIN", "mpris.so")
    with pytest.raises(MusicError):
        desktop_args()
    file = tmp_path / "mpris.so"
    file.touch()
    monkeypatch.setenv("MUSIC_MPRIS_PLUGIN", str(file))
    assert desktop_args() == ["--script=" + str(file)]


def test_apple_keys(monkeypatch):
    from music_cli.state import State

    monkeypatch.setattr("sys.platform", "darwin")
    assert "--input-media-keys=yes" in desktop_args()
    state = State()
    state.update({"event": "client-message", "args": ["music-previous"]})
    assert state.outcome == "previous"
