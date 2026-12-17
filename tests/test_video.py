import pytest

from music_cli.video import Media, MusicError, resolution


def test_resolution():
    m = Media("aac", "file", height=720)
    assert resolution([m], "720p") == m
    with pytest.raises(MusicError):
        resolution([m], "1080p")
