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


def test_listening_request_keeps_seed_or_restarts_release(monkeypatch):
    from music_cli.queueing import ListeningRequest, Queue
    from music_cli.state import State

    a, b = Track("local:a", "First"), Track("local:b", "Second")
    q = Queue([a, b], index=1, repeat="track", volume=37, equalizer="smooth", quality="ask")
    state = State()
    monkeypatch.setattr("music_cli.discovery.registry", lambda: {})
    monkeypatch.setattr("music_cli.recommend.mix_tracks", lambda *args: [a])
    request = ListeningRequest(b, album=False)
    request.worker.join(2)
    request.apply(q, state)
    assert q.tracks == [b, a] and q.index == 0 and not state.outcome
    assert q.quality == "best" and q.repeat == "off" and q.volume == 37
    monkeypatch.setattr(
        "music_cli.albums.from_recording", lambda *args: Album("album", "Set", tracks=[a, b])
    )
    request = ListeningRequest(b, album=True)
    request.worker.join(2)
    request.apply(q, state)
    assert q.tracks == [a, b] and state.outcome == "jump" and q.index == 0
    assert q.equalizer == "smooth"


def test_failed_mix_keeps_queue(monkeypatch):
    from music_cli.queueing import ListeningRequest, Queue
    from music_cli.state import State

    song = Track("local:1", "Song")
    q = Queue([song], repeat="queue")
    monkeypatch.setattr("music_cli.discovery.registry", lambda: {})
    monkeypatch.setattr("music_cli.recommend.mix_tracks", lambda *args: [])
    request = ListeningRequest(song, album=False)
    request.worker.join(2)
    state = State()
    request.apply(q, state)
    assert q.tracks == [song] and q.repeat == "queue" and not state.outcome
    assert "No mix" in state.values["message"]
