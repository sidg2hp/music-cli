import pytest

from music_cli.config import config, settings


def test_config(monkeypatch):
    config("set", "playback.volume", "40")
    with pytest.raises(ValueError):
        config("set", "playback.volume", "101")
    assert settings().playback.volume == 40
    monkeypatch.setenv("MUSIC_VOLUME", "50")
    assert settings().playback.volume == 50
