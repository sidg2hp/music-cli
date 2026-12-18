from music_cli.matching import preference
from music_cli.models import Track


def test_artist_and_cover_preference():
    studio = Track("ytmusic:track:a", "Stairway to Heaven (Remaster)", "Led Zeppelin")
    tribute = Track(
        "ytmusic:track:b", "Stairway to Heaven", "Led Zepagain", "Tribute to Led Zeppelin"
    )
    live = Track("ytmusic:track:c", "Stairway to Heaven (Live)", "Led Zeppelin")
    other = Track("ytmusic:track:d", "Stairway to Heaven", "Other")
    songs = [tribute, live, other, studio]

    def first(query):
        return min(songs, key=lambda t: preference(query, t))

    assert first("led zeppelin stairway to heaven") == studio
    assert first("Led Zeppelin Stairway to Heaven LIVE") == live
    assert first("Stairway to Heaven tribute") == tribute
    assert first("Stairway to Heaven") == other  # stable order without artist evidence


def test_preload(monkeypatch):
    import sys

    from music_cli import streams

    payload = '{"id":"12345678901","formats":[{"url":"https://example.com/test","protocol":"https","acodec":"opus","vcodec":"none"}]}'
    monkeypatch.setattr(
        streams, "command", lambda uid: [sys.executable, "-c", f"print({payload!r})"]
    )
    slot = streams.Preload()
    key = "ytmusic:track:12345678901"
    slot.begin(key)
    assert slot.take(key)[0].codec == "opus"
    assert not slot.take(key)
    slot.begin(key)
    assert not slot.take(key + "changed")
    assert slot.process is None
    slot.begin(key)
    slot.started -= 601
    assert not slot.take(key)


def test_queue_prepares_next(monkeypatch):
    from music_cli import playback
    from music_cli.models import Media
    from music_cli.providers import Provider, Registry

    class Fake(Provider):
        name = "ytmusic"
        capabilities = frozenset({"play"})

        async def formats(self, t, download=False):
            assert t.title == "First"
            return [Media("aac", "first")]

    seen = []

    def begin(slot, key):
        slot.key = key

    def take(slot, key):
        return [Media("aac", "prepared")] if key == slot.key else []

    monkeypatch.setattr(playback.Preload, "begin", begin)
    monkeypatch.setattr(playback.Preload, "take", take)
    monkeypatch.setattr(playback, "listen", lambda t, m: seen.append(m.url) or "finished")
    playback.run_queue(
        Registry(ytmusic=Fake()),
        [Track("ytmusic:track:a", "First"), Track("ytmusic:track:b", "Second")],
        "best",
    )
    assert seen == ["first", "prepared"]
    assert playback.prepared.get() is None


def test_failure_diagnostic_is_sanitized():
    from music_cli.state import State

    s = State()
    s.update({"event": "log-message", "text": "HTTP error 403 for https://host?token=secret"})
    assert s.values["failure"] == "HTTP 403" and "secret" not in repr(s)


def test_audio_fallback(monkeypatch):
    from music_cli import playback
    from music_cli.models import Media
    from music_cli.providers import Provider, Registry

    class Youtube(Provider):
        name = "ytmusic"
        capabilities = frozenset({"play"})

        async def formats(self, t, download=False):
            return [Media("opus", "a"), Media("aac", "b")]

    calls = []

    def play(t, m, pipe=False):
        calls.append((m.codec, pipe))
        return "finished" if pipe else "error"

    monkeypatch.setattr(playback, "listen", play)
    playback.play_one(Registry(ytmusic=Youtube()), Track("ytmusic:track:x", "Demo"), "best")
    assert calls == [("opus", False), ("aac", False), ("opus", True)]


def test_rejected_url_recovers_via_pipe(tmp_path, monkeypatch, capsys):
    import shutil
    import sys
    import threading
    import wave
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    import pytest

    from music_cli import playback, streams
    from music_cli.models import Media
    from music_cli.providers import Provider, Registry
    from music_cli.storage import database

    if not shutil.which("mpv"):
        pytest.skip("requires mpv")
    monkeypatch.setenv("MUSIC_NULL_AUDIO", "1")
    path = tmp_path / "test.wav"
    with wave.open(str(path), "wb") as f:
        f.setparams((1, 2, 16000, 0, "NONE", ""))
        f.writeframes(bytes(32000))
    seen = []

    class Denied(BaseHTTPRequestHandler):
        def do_GET(self):
            seen.append(self.path)
            self.send_error(403)

        def log_message(self, *args):
            pass

    with ThreadingHTTPServer(("127.0.0.1", 0), Denied) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        class Source(Provider):
            name = "ytmusic"
            capabilities = frozenset({"play"})

            async def formats(self, t, download=False):
                return [
                    Media(
                        codec,
                        f"http://127.0.0.1:{server.server_port}/{codec}?secret=private",
                        format_id="251",
                    )
                    for codec in ("opus", "aac")
                ]

        def command(uid):
            return [
                sys.executable,
                "-c",
                "import sys;sys.stdout.buffer.write(open(sys.argv[1],'rb').read())",
                str(path),
                "--dump-single-json",
                "ignored",
            ]

        monkeypatch.setattr(streams, "command", command)
        try:
            result = playback.run_queue(
                Registry(ytmusic=Source()), [Track("ytmusic:track:iXQUu5Dti4g", "Test")], "best"
            )
        finally:
            server.shutdown()
            thread.join(timeout=2)
    assert result == "finished"
    assert {url.split("?")[0] for url in seen} == {"/opus", "/aac"}
    with database() as db:
        assert db.execute("SELECT COUNT(*) FROM play_history").fetchone()[0] == 1
    output = capsys.readouterr()
    assert "secret" not in output.err + output.out


async def test_spotify_edition(respx_mock):
    import json

    from music_cli.models import Album
    from music_cli.spotify import release

    key = "a" * 22
    data = {
        "uri": "spotify:album:" + key,
        "title": "IV Deluxe",
        "subtitle": "Artist",
        "trackList": [{"title": "First"}],
    }
    body = json.dumps({"props": {"pageProps": {"state": {"data": {"entity": data}}}}})
    respx_mock.get("https://open.spotify.com/embed/album/" + key).respond(
        text=f'<script id="__NEXT_DATA__">{body}</script>'
    )

    class Source:
        async def search(self, *args):
            return [Album("a", "IV", "Artist")]

        async def edition(self, artist, title, song):
            assert song == "First"
            return Album("b", title, artist, tracks=[Track("c", song)])

    item = await release(Source(), "https://open.spotify.com/album/" + key + "?si=ignore")
    assert item.id == "b"


def test_spotify_playlist(monkeypatch):
    import pytest

    from music_cli import playlists, spotify
    from music_cli.errors import MusicError
    from music_cli.providers import Registry

    async def collection(url, kind):
        song = {
            "uri": "spotify:track:1",
            "title": "Song",
            "subtitle": "Artist",
            "duration": 92000,
        }
        return {
            "trackList": [
                song,
                dict(song, uri="spotify:track:2", duration=82000),
                song,
                dict(song, uri="spotify:episode:3"),
            ]
        }

    calls = []

    class Provider:
        async def search(self, *args):
            calls.append(args)
            return [
                Track("ytmusic:track:1", "Song", "Tribute"),
                Track("ytmusic:track:2", "Song", "Artist", duration=93),
            ]

    monkeypatch.setattr(spotify, "collection", collection)
    monkeypatch.setattr(playlists, "registry", lambda: Registry(ytmusic=Provider()))
    playlists.import_spotify("demo", "url")
    with playlists.catalog() as db:
        assert [t.id for t in playlists.read(db, "demo")] == ["ytmusic:track:2"] * 2
    with pytest.raises(MusicError, match="already exists"):
        playlists.import_spotify("demo", "url")
    assert len(calls) == 2


def test_doctor_versions(monkeypatch):
    from types import SimpleNamespace

    from music_cli import doctor

    monkeypatch.setattr(doctor.shutil, "which", lambda name: name)
    versions = {"node": "v18.1.1", "deno": "deno 2.2.2"}
    monkeypatch.setattr(
        doctor.subprocess, "run", lambda args, **kw: SimpleNamespace(stdout=versions[args[0]])
    )
    assert not doctor.runtime_available()
    versions["node"] = "v22.0.0"
    assert doctor.runtime_available()


def test_offline_audio(monkeypatch):
    import shutil

    import pytest

    from music_cli.doctor import audio_test

    if not shutil.which("mpv"):
        pytest.skip("requires mpv")
    monkeypatch.setenv("MUSIC_NULL_AUDIO", "1")
    assert audio_test()


def test_artist_named_after_another_song():
    song = Track("ytmusic:track:one", "Natkhat", "Seedhe Maut")
    artist = Track("ytmusic:track:two", "Jigar", "Natkhat")
    assert sorted([song, artist], key=lambda t: preference("natkhat", t))[0] == song
    assert sorted([song, artist], key=lambda t: preference("natkhat jigar", t))[0] == artist
