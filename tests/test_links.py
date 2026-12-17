import httpx
import pytest

from music_cli.discovery import results
from music_cli.errors import MusicError
from music_cli.models import Track
from music_cli.providers import Provider, Registry


class Client(Provider):
    name = "ytmusic"

    async def search(self, query, limit, kind):
        assert query == "Led Zeppelin Stairway to Heaven - Remaster"
        return [
            Track("ytmusic:track:cover", "Stairway to Heaven (Remaster)", "Tribute"),
            Track(
                "ytmusic:track:compilation",
                "Stairway to Heaven (Remaster)",
                "Led Zeppelin",
                "Mothership",
            ),
            Track(
                "ytmusic:track:studio",
                "Stairway to Heaven (Remaster)",
                "Led Zeppelin",
                "Led Zeppelin IV",
            ),
        ]

    async def get(self, key):
        return Track(key, "Demo")


async def test_spotify(respx_mock, monkeypatch):
    url = "https://open.spotify.com/track/5CQ30WqJwcep0pYcV4AMNc"
    route = respx_mock.get(url).mock(
        return_value=httpx.Response(
            200,
            text='<meta property="og:description" content="Led Zeppelin · Led Zeppelin IV · Song · 1971"><meta property="og:title" content="Stairway to Heaven - Remaster"><meta name="music:musician_description" content="Led Zeppelin">',
        )
    )
    sources = Registry(ytmusic=Client())
    (item,) = await results(sources, url + "?si=discard")
    assert item.id == "ytmusic:track:studio"
    assert str(route.calls[0].request.url) == url

    async def missing(*args):
        return []

    monkeypatch.setattr(sources["ytmusic"], "search", missing)
    with pytest.raises(MusicError, match="No matching"):
        await results(sources, url)


async def test_watch_links():
    sources = Registry(ytmusic=Client())
    for link in (
        "https://music.youtube.com/watch?v=iXQUu5Dti4g",
        "https://youtu.be/iXQUu5Dti4g?t=2",
    ):
        (item,) = await results(sources, link)
        assert item.id == "ytmusic:track:iXQUu5Dti4g"
    for link in (
        "https://open.spotify.com/playlist/123",
        "https://example.org/watch?v=iXQUu5Dti4g",
    ):
        with pytest.raises(MusicError):
            await results(sources, link)
    with pytest.raises(MusicError):
        await results(sources, "https://youtu.be/iXQUu5Dti4g", source="local")
