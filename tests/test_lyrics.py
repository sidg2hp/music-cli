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


def test_online_match(respx_mock):
    from music_cli.lyrics import online
    from music_cli.models import Track

    row = {
        "trackName": "Demo",
        "artistName": "Singer",
        "duration": 100,
        "syncedLyrics": "[00:01]first\n[00:04]next",
    }
    route = respx_mock.get("https://lrclib.net/api/search").respond(
        json=[dict(row, duration=115, syncedLyrics="[00:00]wrong"), row]
    )
    timeline = online(Track("ytmusic:track:x", "Demo (Remaster)", "Singer", duration=100))
    assert route.calls[0].request.url.params["track_name"] == "Demo"
    assert timeline.current(6) == "next" and timeline.current(2) == "first"


def test_private_lyrics(monkeypatch):
    from music_cli.lyrics import toggle
    from music_cli.models import Track
    from music_cli.state import State
    from music_cli.storage import private

    token = private.set(True)
    monkeypatch.setattr(
        "music_cli.lyrics.Pending", lambda t: pytest.fail("unexpected online lookup")
    )
    try:
        s = State()
        toggle(Track("ytmusic:track:x", "Demo"), s)
        assert "private" in s.values["lyrics"]
    finally:
        private.reset(token)
