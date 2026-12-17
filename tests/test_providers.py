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
