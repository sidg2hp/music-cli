from music_cli.albums import listing
from music_cli.models import Album, Track


def test_listing():
    album = Album("a", "Title", tracks=[Track("x", "Song", disc=2, number=3)])
    assert listing(album).startswith("2.03")


def test_order():
    from music_cli.queueing import Queue

    q = Queue([Track("1", "A"), Track("2", "B")])
    assert q.advance("next") and q.advance("previous")
    assert q.index == 0
