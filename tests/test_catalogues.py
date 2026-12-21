import sys
from types import SimpleNamespace

import httpx
import pytest

from music_cli.archive import BASE, Archive
from music_cli.errors import MusicError
from music_cli.jamendo import Jamendo
from music_cli.metadata import cover
from music_cli.youtube import YouTube


async def test_archive_round_trip(respx_mock):
    respx_mock.get(BASE + "/advancedsearch.php").respond(
        json={"response": {"docs": [{"identifier": "disc"}]}}
    )
    respx_mock.get(BASE + "/metadata/disc").respond(
        json={
            "metadata": {
                "title": "Moon",
                "creator": ["Sky"],
                "collection": ["netlabels"],
                "licenseurl": "https://creativecommons.org/licenses/by/4.0/",
            },
            "files": [
                {
                    "name": "a song.flac",
                    "source": "original",
                    "title": "Moon",
                    "length": "10",
                    "size": "250000",
                }
            ],
        }
    )
    a = Archive()
    (track,) = await a.search("Moon", 10, "track")
    assert await a.get(track.id) == track
    assert (await a.get("archive:disc")).tracks == [track]
    (variant,) = await a.formats(track, True)
    assert variant.kbps == 200 and variant.url.endswith("a%20song.flac")
    with pytest.raises(MusicError):
        await a.get("archive:disc:missing")
    with pytest.raises(MusicError):
        await a.load("../private")


async def test_jamendo_album(respx_mock):
    j = Jamendo("fake")
    base = "https://api.jamendo.com/v3.0/"
    row = {"name": "Release", "id": "1", "artist_name": "Artist", "releasedate": "2021-02-01"}
    respx_mock.get(base + "albums/").respond(json={"results": [row]})
    respx_mock.get(base + "albums/tracks/").respond(
        json={
            "results": [
                {
                    **row,
                    "tracks": [
                        {"name": "B", "position": "2", "id": "3"},
                        {"name": "A", "position": "1", "id": "2"},
                    ],
                }
            ]
        }
    )
    (a,) = await j.search("Release", 2, "album")
    album = await j.get(a.id)
    assert [t.title for t in album.tracks] == ["A", "B"]
    route = respx_mock.get(base + "tracks/")
    route.respond(json={"headers": {"status": "failed"}})
    with pytest.raises(MusicError):
        await j.get("jamendo:2")
    route.respond(json={"results": []})
    with pytest.raises(MusicError):
        await j.get("jamendo:2")


async def test_youtube_playback(monkeypatch):
    row = {"title": "Song", "videoId": "abc", "artists": [{"name": "Artist"}]}
    client = SimpleNamespace(
        search=lambda *a, **kw: [row, {}],
        get_album=lambda key: {
            "title": "Album",
            "year": "1971",
            "tracks": [dict(row, album="Album"), dict(row, isAvailable=False)],
        },
        get_song=lambda key: {"videoDetails": row},
    )
    monkeypatch.setitem(sys.modules, "ytmusicapi", SimpleNamespace(YTMusic=lambda: client))
    provider = YouTube()
    (t,) = await provider.search("song", 1, "video")
    assert (await provider.get(t.id)).link.endswith("abc")
    (track,) = (await provider.get("ytmusic:album:x")).tracks
    assert (track.title, track.album, track.year) == ("Song", "Album", "1971")
    assert "play" in provider.capabilities and "download" not in provider.capabilities
    row = {
        "url": "https://example.org/media",
        "protocol": "https",
        "acodec": "opus",
        "vcodec": "vp9",
        "height": 360,
    }
    monkeypatch.setattr("music_cli.streams.resolve", lambda uid: [row])
    assert (await provider.formats(t))[0].height == 360
    assert not await provider.formats(t, True)


def test_cover_rejects_text(respx_mock):
    route = respx_mock.get("https://example.org/art")
    route.mock(return_value=httpx.Response(200, content=b"text"))
    assert cover("https://example.org/art") is None
    route.respond(content=b"\x89PNGdata")
    assert cover("https://example.org/art").mime == "image/png"


def test_variants():
    from music_cli.streams import variants

    row = {
        "url": "https://example.org/media",
        "protocol": "https",
        "acodec": "opus",
        "vcodec": "none",
        "abr": 130.2,
        "http_headers": {"User-Agent": "agent"},
    }
    items = variants(
        [
            row,
            dict(row, has_drm=True),
            dict(row, protocol="http"),
            dict(row, acodec="none"),
            dict(row, vcodec="vp9"),
        ]
    )
    assert len(items) == 1 and items[0].user_agent == "agent"
    assert items[0].kbps == 130 and items[0].estimated and not items[0].lossless
    assert "https" not in repr(items[0])


async def test_catalogue_order(monkeypatch):
    from music_cli.discovery import results
    from music_cli.providers import Registry

    rows = [
        {
            "videoId": "original",
            "artists": [{"name": "Led Zeppelin"}],
            "title": "Stairway to Heaven (Remaster)",
        },
        {"videoId": "cover", "artists": [{"name": "A Tribute"}], "title": "Stairway to Heaven"},
    ]
    client = SimpleNamespace(search=lambda *a, **kw: rows)
    monkeypatch.setitem(sys.modules, "ytmusicapi", SimpleNamespace(YTMusic=lambda: client))
    found = await results(Registry(ytmusic=YouTube()), "Stairway to Heaven")
    assert [t.artist for t in found] == ["Led Zeppelin", "A Tribute"]


def test_first_playback(monkeypatch):
    from typer.testing import CliRunner

    from music_cli.__main__ import app

    rows = [
        {"videoId": "one", "title": "Song", "artists": [{"name": "Artist"}]},
        {"videoId": "two", "title": "Song", "artists": [{"name": "Tribute"}]},
    ]
    client = SimpleNamespace(search=lambda *args, **kw: rows)
    monkeypatch.setitem(sys.modules, "ytmusicapi", SimpleNamespace(YTMusic=lambda: client))
    played = []
    monkeypatch.setattr(
        "music_cli.__main__.run_queue", lambda sources, tracks, *args: played.extend(tracks)
    )
    result = CliRunner().invoke(app, ["play", "Artist Song", "--source", "ytmusic", "--first"])
    assert result.exit_code == 0
    assert [t.id for t in played] == ["ytmusic:track:one"]


def test_resolver(monkeypatch):
    import subprocess

    from music_cli.streams import resolve

    def fake(cmd, **kw):
        assert "--ignore-config" in cmd and "--dump-single-json" in cmd
        assert cmd[-1] == "https://www.youtube.com/watch?v=iXQUu5Dti4g"
        assert kw["timeout"] and kw["capture_output"]
        return SimpleNamespace(stdout=b'{"id":"iXQUu5Dti4g","formats":[{"acodec":"opus"}]}')

    monkeypatch.setattr(subprocess, "run", fake)
    assert resolve("iXQUu5Dti4g")[0]["acodec"] == "opus"
    with pytest.raises(MusicError):
        resolve("bad/id")


async def test_ambiguous_title_adds_distinct_exact_recordings(monkeypatch):
    from music_cli.discovery import results
    from music_cli.providers import Registry

    def row(key, title, artist):
        return {"videoId": key, "title": title, "artists": [{"name": artist}]}

    regular = [
        row("one", "Rog", "A"),
        row("other", "Longer Rog", "C"),
        row("two", "ROG", "B"),
        row("last", "Something", "D"),
    ]
    calls = []

    def search(query, **kw):
        calls.append(query)
        if query == "rog indie":
            return [regular[0], row("bad", "Other", "Someone"), row("three", "Rog", "Darzi")]
        return regular

    client = SimpleNamespace(search=search)
    monkeypatch.setitem(sys.modules, "ytmusicapi", SimpleNamespace(YTMusic=lambda: client))
    providers = Registry(ytmusic=YouTube())
    found = await results(providers, "rog", limit=4)
    assert [t.artist for t in found] == ["A", "B", "Darzi", "C"]
    assert calls == ["rog", "rog indie"]
    calls.clear()
    await results(providers, "Darzi Rog", limit=4)
    await results(providers, "rog", limit=1)
    assert calls == ["Darzi Rog", "rog"]


async def test_title_expansion_failure_keeps_primary_results(monkeypatch):
    from music_cli.discovery import results
    from music_cli.providers import Registry

    def search(query, **kw):
        if query != "title":
            raise TimeoutError
        return [
            {"title": "Title", "artists": [{"name": key}], "videoId": key}
            for key in ("one", "two")
        ]

    client = SimpleNamespace(search=search)
    monkeypatch.setitem(sys.modules, "ytmusicapi", SimpleNamespace(YTMusic=lambda: client))
    found = await results(Registry(ytmusic=YouTube()), "title")
    assert [t.artist for t in found] == ["one", "two"]


def test_radio_tracks_keep_provider_order(monkeypatch):
    from music_cli.models import Track
    from music_cli.providers import Registry
    from music_cli.recommend import mix_tracks

    seed = Track("ytmusic:track:abcdefghijk", "Seed", "Original")
    row = {
        "videoId": "12345678901",
        "title": "Next",
        "length": "3:04",
        "artists": [{"name": "Elsewhere"}],
    }
    playlist = {
        "tracks": [
            {"videoId": "abcdefghijk"},
            {},
            None,
            dict(row, videoType="MUSIC_VIDEO_TYPE_OMV"),
            dict(row, isAvailable=False),
            row,
            row,
            dict(row, videoId="12345678902", title="Last"),
        ]
    }
    client = SimpleNamespace(get_watch_playlist=lambda **kw: playlist)
    monkeypatch.setitem(sys.modules, "ytmusicapi", SimpleNamespace(YTMusic=lambda: client))
    sources = Registry(ytmusic=YouTube())
    tracks = mix_tracks(sources, seed, 2)
    assert [(t.title, t.artist, t.duration) for t in tracks] == [
        ("Next", "Elsewhere", 184),
        ("Last", "Elsewhere", 184),
    ]
    assert len(mix_tracks(sources, seed, 1)) == 1
    playlist["tracks"][0] = {"videoId": "wrong"}
    monkeypatch.setattr("music_cli.recommend.related_tracks", lambda *args: [seed])
    assert mix_tracks(sources, seed, 1) == [seed]


def test_whole_album_uses_release_id_across_recording_editions(monkeypatch):
    from music_cli.albums import from_recording
    from music_cli.providers import Registry

    row = {"videoId": "seed", "title": "Second", "album": {"name": "Record", "id": "release"}}

    def album(key):
        assert key == "release"
        return {
            "title": "Record",
            "tracks": [
                {"title": "First", "videoId": "one"},
                {"title": "Unavailable", "isAvailable": False, "videoId": "two"},
                {"title": "Second", "videoId": "different"},
            ],
        }

    client = SimpleNamespace(get_album=album)
    monkeypatch.setitem(sys.modules, "ytmusicapi", SimpleNamespace(YTMusic=lambda: client))
    provider = YouTube()
    sources = Registry(ytmusic=provider)
    seed = provider.parse(row, "track")
    result = from_recording(sources, seed)
    assert [t.title for t in result.tracks] == ["First", "Second"]
    assert all(t.album_id == "ytmusic:album:release" for t in result.tracks)
    seed.album_id = ""
    client.get_watch_playlist = lambda **kw: {"tracks": [row]}
    assert from_recording(sources, seed).id == result.id
    client.get_watch_playlist = lambda **kw: {"tracks": [dict(row, videoId="unrelated")]}
    with pytest.raises(MusicError, match="No album"):
        from_recording(sources, seed)
