import pytest

from music_cli.audio import Media, select
from music_cli.errors import MusicError


def test_quality():
    choices = [Media("flac", "a"), Media("opus", "b", 128), Media("mp3", "c", 64)]
    for i, q in enumerate(["best", "128k", "low"]):
        assert select(choices, q) == choices[i]
    with pytest.raises(MusicError):
        select(choices[1:], "lossless")


def test_mean_rate_is_not_an_exact_rate():
    from music_cli.audio import describe

    m = Media("mp3", "url", 128, estimated=True)
    assert "~128" in describe(m)
    with pytest.raises(MusicError):
        select([m], "128k")
