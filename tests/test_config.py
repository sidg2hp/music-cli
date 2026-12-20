import pytest

from music_cli.config import config, settings


def test_config(monkeypatch):
    config("set", "playback.volume", "40")
    with pytest.raises(ValueError):
        config("set", "playback.volume", "101")
    assert settings().playback.volume == 40
    monkeypatch.setenv("MUSIC_VOLUME", "50")
    assert settings().playback.volume == 50


def test_equalizer_presets_and_custom_gains():
    from typer.testing import CliRunner

    from music_cli.__main__ import app
    from music_cli.equalizer import graph

    runner = CliRunner()
    assert "treble-boost" in runner.invoke(app, ["eq"]).stdout
    assert runner.invoke(app, ["eq", "Bass Boost"]).exit_code == 0
    assert settings().playback.equalizer == "bass-boost"
    assert runner.invoke(app, ["eq", "custom", "--bass", "5", "--treble", "-2"]).exit_code == 0
    assert settings().playback.eq_gains == (5, 0, -2)
    assert "volume=-5dB" in graph("custom") and "g=-2" in graph("custom")
    for args in (["smooth", "--mid", "2"], ["custom", "--bass", "13"], ["unknown"]):
        assert runner.invoke(app, ["eq", *args]).exit_code == 2
        assert settings().playback.equalizer == "custom"
    config("set", "playback.equalizer", "bright")
    assert "7000" in graph(settings().playback.equalizer)
