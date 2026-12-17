import pytest

from music_cli.audio import Media, select
from music_cli.errors import MusicError


def test_quality():
    choices = [Media("flac", "a"), Media("opus", "b", 128), Media("mp3", "c", 64)]
    for i, q in enumerate(["best", "128k", "low"]):
        assert select(choices, q) == choices[i]
    with pytest.raises(MusicError):
        select(choices[1:], "lossless")
