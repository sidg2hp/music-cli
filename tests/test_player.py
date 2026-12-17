import pytest

from music_cli.player import MusicError, Player


def test_missing(monkeypatch):
    monkeypatch.setenv("PATH", "")
    with pytest.raises(MusicError):
        Player(50)
