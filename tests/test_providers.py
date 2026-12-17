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
