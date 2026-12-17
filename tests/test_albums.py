from music_cli.albums import listing
from music_cli.models import Album, Track


def test_listing():
    album = Album("a", "Title", tracks=[Track("x", "Song", disc=2, number=3)])
    assert listing(album).startswith("2.03")
