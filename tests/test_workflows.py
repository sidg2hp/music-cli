import json
import sys
import wave

import pytest
from typer.testing import CliRunner

from music_cli.__main__ import app, main
from music_cli.config import config
from music_cli.controls import State, command
from music_cli.errors import MusicError
from music_cli.local import Local
from music_cli.models import Track
from music_cli.queueing import Queue, active, browse
from music_cli.storage import favorite, record


@pytest.fixture
def songs(tmp_path, monkeypatch):
    config("set", "search.archive", "false")
    config("set", "search.experimental", "false")
    config("set", "search.directories", json.dumps([str(tmp_path)]))
    for title in ("First", "Second"):
        with wave.open(str(tmp_path / (title + ".wav")), "wb") as f:
            f.setparams((1, 2, 8000, 0, "NONE", ""))
            f.writeframes(bytes(16000))
    tracks = [
        Track("local:" + str(tmp_path / (title + ".wav")), title, "Artist", "Set", number=i)
        for i, title in enumerate(("First", "Second"), 1)
    ]
    monkeypatch.setattr(Local, "scan", lambda self: iter(reversed(tracks)))
    return tracks


def invoke(*args, input=None):
    result = CliRunner().invoke(app, list(args), input=input)
    assert result.exit_code == 0, (result.output, result.exception)
    return result.stdout


def test_album(songs, tmp_path, monkeypatch):
    out = invoke("album", "Set", "--list-only")
    assert out.index("First") < out.index("Second")
    played = []
    monkeypatch.setattr(
        "music_cli.playback.listen", lambda t, m: played.append(t.title) or "finished"
    )
    invoke("album", "Set", "--quality", "best")
    assert played == ["First", "Second"]
    output = tmp_path / "exports"
    for _ in range(2):
        invoke("download", "Set", "--album", "--output", str(output), input="y\n")
    assert len(list(output.rglob("*.wav"))) == 2
    invoke("download", songs[0].id, "--output", str(tmp_path / "single"))
    assert len(list((tmp_path / "single").rglob("*.wav"))) == 1


def test_favorites_history(songs):
    t = songs[0]
    assert favorite(t) == "Saved" and favorite(t) == "Removed"
    invoke("favorites", "add", t.id)
    assert "First" in invoke("favorites")
    invoke("favorites", "remove", t.id)
    assert not invoke("favorites")
    record(t, 10)
    assert json.loads(invoke("history", "--json"))[0]["position"] == 10
    invoke("history", "clear", input="y\n")
    assert not json.loads(invoke("history", "--json"))
    assert "First" in invoke("search", "First")
    assert json.loads(invoke("info", t.id))["title"] == "First"
    assert "mpv" in invoke("doctor")


def test_queue_edit(songs, monkeypatch):
    q = Queue(songs.copy())
    choices = iter([1, "jump", 0, "remove", songs[0], 0, "clear"])
    monkeypatch.setattr("music_cli.picker.pick", lambda *a: next(choices))
    monkeypatch.setattr("typer.prompt", lambda *a: "First")
    assert browse(q, "queue") == "jump"
    assert q.advance("jump") and q.index == 1
    browse(q, "queue")
    assert q.tracks == [songs[1]]
    browse(q, "add")
    assert len(q.tracks) == 2
    browse(q, "queue")
    assert q.tracks == [songs[1]]
    token = active.set(q)
    try:
        state = State({"volume": 100})
        calls = []
        for key in ["up", "r", "s", "n", "d", "h", "escape"]:
            command(key, state, lambda *c: calls.append(c))
        assert q.repeat == "track" and q.original and state.help
        assert state.outcome == "back" and calls[0][-1] == 100
    finally:
        active.reset(token)


def test_errors(songs, monkeypatch, capsys):
    from music_cli.playback import run_queue

    for args in [([], "off"), (songs, "invalid")]:
        with pytest.raises(MusicError):
            run_queue({}, args[0], "best", args[1])
    monkeypatch.setattr(sys, "argv", ["music", "search", "x", "--source", "missing", "--json"])
    with pytest.raises(SystemExit):
        main()
    assert json.loads(capsys.readouterr().err)["error"] == "MusicError"


def test_saved_playlist(songs, monkeypatch):
    from music_cli.playlists import catalog, read, remove

    name = "Café mix"
    invoke("playlist", "create", name)
    invoke("playlist", "add", name, "Set", "--album")
    invoke("playlist", "add", name, songs[0].id)
    assert "3 tracks" in invoke("playlist", "list")
    assert "Second" in invoke("playlist", "show", name)
    with pytest.raises(MusicError):
        remove(name, 0)
    invoke("playlist", "remove", name, "1")
    played = []
    monkeypatch.setattr(
        "music_cli.playback.listen", lambda t, m: played.append(t.title) or "finished"
    )
    invoke("playlist", "play", name)
    assert played == ["Second", "First"]
    invoke("playlist", "delete", name, input="n\n")
    with catalog() as db:
        assert len(read(db, name)) == 2
    invoke("playlist", "delete", name, input="y\n")
    assert name not in invoke("playlist", "list")


def test_m3u8(tmp_path, songs):
    from music_cli.playlists import catalog, export_file, import_file, read

    path = tmp_path / "mix.m3u8"
    path.write_text("#EXTM3U\nSecond.wav\nFirst.wav\nSecond.wav\n", encoding="utf-8-sig")
    invoke("playlist", "import", "mix", str(path))
    out = tmp_path / "other" / "é.m3u8"
    invoke("playlist", "export", "mix", str(out))
    assert "../Second.wav" in out.read_text("utf8")
    with pytest.raises(MusicError):
        export_file("mix", out)
    import_file("roundtrip", out)
    with catalog() as db:
        assert read(db, "mix") == read(db, "roundtrip")
    for line in ("missing.wav", "https://example.org/x.mp3"):
        path.write_text("First.wav\n" + line, "utf8")
        with pytest.raises(MusicError):
            import_file("partial", path)
        with catalog() as db:
            with pytest.raises(MusicError):
                read(db, "partial")


def test_artist(songs):
    listing = invoke("artist", "Artist", "--source", "local")
    assert "Albums" in listing and "First" in listing and "Second" in listing


def test_related(songs):
    out = invoke("similar", "First", "--source", "local")
    assert "Second" in out and "First" not in out


def test_radio(songs, monkeypatch):
    calls = []
    monkeypatch.setattr(
        "music_cli.playback.listen", lambda t, m: calls.append(t.title) or "finished"
    )
    invoke("radio", "First", "--source", "local", "--once")
    assert calls == ["First", "Second"]
    q = Queue(songs.copy(), 1, "radio")
    assert q.advance("next") and q.index == 0 and q.tracks[0] == songs[0]


def test_stats(songs):
    from music_cli.storage import database

    record(songs[0], 5)
    record(songs[0], 6)
    record(songs[1], 7)
    with database() as db:
        db.execute("UPDATE play_history SET played='2001-01-01' WHERE id=?", (songs[1].id,))
    current = json.loads(invoke("stats", "--json", "--month"))
    assert current["plays"] == 2 and current["recordings"] == 1
    assert current["top"][0]["label"].startswith("First")
    assert "3 plays" in invoke("stats")
    invoke("history", "clear", input="y\n")
    assert json.loads(invoke("stats", "--json"))["plays"] == 0


def test_mix_preview_and_play_once(songs, monkeypatch):
    assert "02. Second" in invoke("mix", "First", "--source", "local", "--list-only")
    played = []
    monkeypatch.setattr("music_cli.playback.run_queue", lambda *a: played.append(a))
    invoke("mix", "First", "--first", "--limit", "1")
    assert [t.title for t in played[0][1]] == ["First", "Second"]
    assert played[0][2:] == ("best", "off", False)
    invoke("radio", "First", "--first")
    assert played[1][3:] == ("radio", False)


def test_whole_album_from_second_track(songs, monkeypatch):
    calls = []
    monkeypatch.setattr("music_cli.__main__.run_queue", lambda *args: calls.append(args))
    invoke("album", "Second", "--source", "local", "--from-track", "--first")
    assert calls[0][1] == songs and calls[0][2:] == ("best", "off", False)
    invoke("album", "Set", "--source", "local", "--first", "--list-only")
    assert len(calls) == 1
