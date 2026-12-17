import pytest

from music_cli.video import Media, MusicError, resolution


def test_resolution():
    m = Media("aac", "file", height=720)
    assert resolution([m], "720p") == m
    with pytest.raises(MusicError):
        resolution([m], "1080p")


def test_video_switch():
    from music_cli.controls import State, command

    sent = []
    s = State()
    command("v", s, lambda *c: sent.append(c))
    assert not sent
    s.values["video-available"] = True
    command("v", s, lambda *c: sent.append(c))
    assert sent == [("cycle", "video")]
