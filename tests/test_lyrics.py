import pytest

from music_cli.lyrics import MusicError, lyrics, sidecar


def test_sidecars(tmp_path, capsys):
    path = tmp_path / "song.wav"
    path.touch()
    with pytest.raises(MusicError):
        sidecar(path)
    path.with_suffix(".txt").write_text("Morning", "utf-8-sig")
    lyrics(path)
    assert capsys.readouterr().out.strip() == "Morning"
    path.with_suffix(".lrc").write_text("[00:01.00]Morning", "utf8")
    assert sidecar(path).startswith("[00:01")


def test_lrc_seeking():
    from music_cli.lyrics import Timeline

    text = Timeline("[offset:+250]\n[00:01.50][01:10.5]One\n[00:03]Two")
    assert text.current(0) == "…"
    assert text.current(1.25) == "One"
    assert text.current(7) == "Two"
    assert text.current(71) == "One"
    assert text.current(4) == "Two"


def test_overlay(tmp_path):
    from music_cli.lyrics import toggle
    from music_cli.models import Media, Track
    from music_cli.state import State
    from music_cli.view import render

    t = Track("local:" + str(tmp_path / "demo.mp3"), "Demo")
    (tmp_path / "demo.lrc").write_text("[00:02]Hello", "utf8")
    s = State({"time-pos": 3})
    toggle(t, s)
    assert "Hello" in render(t, Media("mp3", ""), s)
    toggle(t, s)
    assert "lyrics" not in s.values
