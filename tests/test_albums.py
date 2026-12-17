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


def test_shuffle_repeat():
    from music_cli.queueing import Queue

    items = [Track(str(i), str(i)) for i in range(8)]
    q = Queue(items.copy(), 3, "track")
    q.shuffle()
    assert q.tracks[q.index] == items[3] and q.advance("finished") and q.index == 0
    q.shuffle()
    assert q.tracks == items and q.index == 3
