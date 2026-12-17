import pytest

from music_cli.archive import MusicError, release


def test_archive_license():
    data = {
        "metadata": {"title": "A", "collection": ["netlabels"]},
        "files": [
            {"name": "a.flac", "source": "original"},
            {"name": "b.mp3", "original": "a.flac"},
            {"name": "private.mp3", "source": "original", "private": True},
        ],
    }
    with pytest.raises(MusicError):
        release("id", data)
    data["metadata"]["licenseurl"] = "https://creativecommons.org/licenses/by/4.0/"
    a, choices = release("id", data)
    assert len(a.tracks) == 1
    assert [m.codec for m in choices[a.tracks[0].id]] == ["flac", "mp3"]


async def test_cache_reuse():
    from music_cli.archive import Archive

    a = Archive()
    a.releases["test"] = ("album", {})
    assert (await a.load("test"))[0] == "album"
