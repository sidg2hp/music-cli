import pytest

from music_cli.models import Track
from music_cli.providers import MusicError, Provider, Registry


class Fake(Provider):
    name = "fake"
    capabilities = frozenset(["track"])

    async def search(self, query, limit, kind):
        return [Track("fake:1", query)]


async def test_registry():
    r = Registry()
    r.add(Fake())
    assert await r.source("fake:1").formats(Track("fake:1", "song")) == []
    with pytest.raises(MusicError):
        r.source("unknown:x")


async def test_permissions(monkeypatch):
    from music_cli.jamendo import Jamendo

    j = Jamendo("dummy")

    async def request(*args, **kw):
        return [
            {
                "audiodownload_allowed": False,
                "audiodownload": "https://invalid/",
                "audio": "https://example.org/" + kw["audioformat"],
            }
        ]

    monkeypatch.setattr(j, "request", request)
    t = Track("jamendo:1", "A")
    assert not await j.formats(t, True)
    assert len(await j.formats(t)) == 4


async def test_partial_search():
    from music_cli.discovery import results

    class Broken(Fake):
        name = "offline"

        async def search(self, *args):
            raise TimeoutError

    r = Registry()
    r.add(Broken())
    r.add(Fake())
    assert (await results(r, "song"))[0].id == "fake:1"


async def test_disabled():
    from music_cli.discovery import results

    with pytest.raises(MusicError):
        await results(Registry(), "jamendo:1")


async def test_source_filter_precedes_id_and_path(tmp_path):
    from music_cli.discovery import results

    sources = Registry(local=Fake(), archive=Fake())
    with pytest.raises(MusicError, match="conflicts"):
        await results(sources, "archive:test", source="local")
    song = tmp_path / "test.wav"
    song.touch()
    with pytest.raises(MusicError, match="local"):
        await results(sources, str(song), source="archive")


async def test_malformed_metadata_does_not_break_search():
    from music_cli.discovery import results

    class Partial(Fake):
        async def search(self, *args):
            return [
                Track("fake:1", "Broken", artist=42),
                Track("fake:2", "Demo"),
                Track("fake:3", ["Malformed"]),
            ]

    sources = Registry(fake=Partial())
    assert await results(sources, "Demo") == [Track("fake:2", "Demo")]


async def test_provider_contract():
    from music_cli.discovery import results

    class External(Fake):
        async def get(self, key):
            return Track(key, "Demo")

        async def search(self, *args):
            return [Track("local:bad", "Wrong source"), Track("fake:1", "Demo")]

    r = Registry()
    r.add(External())
    assert (await results(r, "fake:1")) == await results(r, "Demo")
    with pytest.raises(MusicError, match="Duplicate"):
        r.add(External())
    with pytest.raises(MusicError, match="not enabled"):
        await results(r, "audius:abc")
    with pytest.raises(MusicError, match="conflicts"):
        await results(r, "fake:1", source="local")
    broken = External()
    broken.name = "bad:name"
    with pytest.raises(MusicError, match="Invalid"):
        r.add(broken)


async def test_audius(monkeypatch):
    from music_cli.audio import select
    from music_cli.config import config
    from music_cli.discovery import registry, results

    assert "audius" not in registry()
    config("set", "search.audius", "true")
    providers = registry()
    p = providers["audius"]
    row = {
        "id": "abc",
        "title": "Test",
        "is_streamable": True,
        "is_stream_gated": False,
        "access": {"stream": True},
    }

    async def request(path, **kw):
        if path == "search":
            return [None, {}, dict(row, is_stream_gated=True), dict(row, access={}), row]
        assert path == "abc"
        return row

    monkeypatch.setattr(p, "request", request)
    (t,) = await results(providers, "Test", source="audius")
    assert [t] == await results(providers, "audius:abc")
    assert not await p.formats(t, True)
    streams = await p.formats(t)
    assert "/abc/stream?" in streams[0].url
    with pytest.raises(MusicError):
        select(streams, "lossless")
    row["access"] = {"stream": False}
    with pytest.raises(MusicError, match="unavailable"):
        await p.formats(t)
    with pytest.raises(MusicError, match="Invalid"):
        await p.get("audius:../abc")


def test_plugin_allowlist(monkeypatch):
    from types import SimpleNamespace

    from music_cli.config import config
    from music_cli.discovery import registry

    loaded = []

    def entry(name, factory):
        def load():
            loaded.append(name)
            return factory

        return SimpleNamespace(name=name, load=load)

    def broken():
        raise RuntimeError("secret")

    entries = [
        entry("local", Fake),
        entry("fake", Fake),
        entry("disabled", Fake),
        entry("broken", broken),
        entry("duplicate", Fake),
        entry("duplicate", Fake),
    ]
    monkeypatch.setattr("music_cli.plugins.entry_points", lambda **kw: entries)
    assert "fake" not in registry() and not loaded
    config("set", "search.plugins", '["broken","local","duplicate","fake","fake"]')
    sources = registry()
    assert loaded == ["broken", "fake"]
    assert isinstance(sources["fake"], Fake)
    assert sources["local"].name == "local"


async def test_subsonic(monkeypatch):
    from urllib.parse import parse_qs, urlsplit

    from music_cli.subsonic import Subsonic

    monkeypatch.setenv("SUBSONIC_USER", "listener")
    monkeypatch.setenv("SUBSONIC_PASSWORD", "private-value")
    for base in ["http://localhost", "https://user@host", "https://example.org/?token=bad"]:
        monkeypatch.setenv("SUBSONIC_URL", base)
        with pytest.raises(MusicError):
            Subsonic()
    monkeypatch.setenv("SUBSONIC_URL", "https://example.org/music/")
    p = Subsonic()
    song = {"title": "Demo", "id": "123", "track": 2, "suffix": "flac"}
    album = {"name": "Demo", "id": "321", "song": [song, dict(song, id="007", track=1)]}

    async def request(endpoint, **kw):
        if endpoint == "search3":
            assert kw["songCount"] == 0 and kw["albumCount"] == 5
            return {"searchResult3": {"album": [album]}}
        if endpoint == "getAlbum":
            return {"album": album}
        assert endpoint == "getSong" and kw["id"] == "123"
        return {"song": song}

    monkeypatch.setattr(p, "request", request)
    (hit,) = await p.search("Demo", 5, "album")
    release = await p.get(hit.id)
    assert [t.number for t in release.tracks] == [1, 2]
    t = await p.get("subsonic:123")
    (m,) = await p.formats(t)
    assert m.lossless and "private-value" not in m.url
    assert "listener" not in repr(m) + repr(t)
    params = parse_qs(urlsplit(m.url).query)
    assert params["format"] == ["raw"] and params["id"] == ["123"]
    assert m.url != (await p.formats(t))[0].url
    assert not await p.formats(t, True)


def test_provider_listing(monkeypatch, capsys):
    import json

    from music_cli.__main__ import providers
    from music_cli.config import config

    monkeypatch.setenv("SUBSONIC_URL", "https://private.example.org")
    monkeypatch.setenv("SUBSONIC_USER", "listener")
    monkeypatch.setenv("SUBSONIC_PASSWORD", "secret")
    config("set", "search.subsonic", "true")
    config("set", "search.audius", "true")
    capsys.readouterr()
    providers(json=True)
    raw = capsys.readouterr().out
    data = json.loads(raw)
    assert data["audius"] == ["play", "track"]
    assert data["subsonic"] == ["album", "play", "track"]
    assert not any(word in raw for word in ("private.example.org", "listener", "secret"))


async def test_subsonic_protocol(monkeypatch):
    import httpx

    from music_cli.subsonic import Subsonic

    monkeypatch.setenv("SUBSONIC_URL", "https://example.org/library")
    monkeypatch.setenv("SUBSONIC_USER", "demo")
    monkeypatch.setenv("SUBSONIC_PASSWORD", "sesame")
    monkeypatch.setattr("music_cli.subsonic.secrets.token_hex", lambda size: "c19b2d")

    async def respond(client, url):
        request = httpx.Request("GET", url)
        assert request.url.path == "/library/rest/search3.view"
        assert request.url.params["t"] == "26719a1196d2a940705a59634eb18eab"
        assert request.url.params["query"] == "A & B"
        return httpx.Response(
            200,
            request=request,
            json={"subsonic-response": {"status": "failed", "error": {"message": "private"}}},
        )

    monkeypatch.setattr(httpx.AsyncClient, "get", respond)
    with pytest.raises(MusicError, match="Subsonic request failed") as error:
        await Subsonic().search("A & B", 1, "track")
    assert "private" not in str(error.value)
