from music_cli.matching import preference
from music_cli.models import Track


def test_artist_and_cover_preference():
    studio = Track("ytmusic:track:a", "Stairway to Heaven (Remaster)", "Led Zeppelin")
    tribute = Track(
        "ytmusic:track:b", "Stairway to Heaven", "Led Zepagain", "Tribute to Led Zeppelin"
    )
    live = Track("ytmusic:track:c", "Stairway to Heaven (Live)", "Led Zeppelin")
    other = Track("ytmusic:track:d", "Stairway to Heaven", "Other")
    songs = [tribute, live, other, studio]

    def first(query):
        return min(songs, key=lambda t: preference(query, t))

    assert first("led zeppelin stairway to heaven") == studio
    assert first("Led Zeppelin Stairway to Heaven LIVE") == live
    assert first("Stairway to Heaven tribute") == tribute
    assert first("Stairway to Heaven") == other  # stable order without artist evidence
