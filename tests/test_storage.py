from music_cli.storage import database


def test_schema():
    for _ in range(2):
        with database() as db:
            assert db.execute("pragma user_version").fetchone()[0] == 1


def test_history():
    from music_cli.models import Track
    from music_cli.storage import record

    record(Track("id", "song"), 5)
    with database() as db:
        assert db.execute("SELECT position FROM play_history").fetchone()[0] == 5


def test_resume():
    from music_cli.models import Track
    from music_cli.queueing import Queue
    from music_cli.storage import checkpoint, restore

    q = Queue([Track("x", "X"), Track("y", "Y")], 1, position=15)
    q.shuffle()
    q.lyrics_enabled = True
    checkpoint(q)
    restored = restore()
    assert restored.lyrics_enabled is None
    restored.shuffle()
    assert restored.index == 1 and restored.position == 15


def test_private(tmp_path):
    from music_cli.storage import checkpoint, private, record

    token = private.set(True)
    try:
        record(None, 0)
        checkpoint(None)
        assert not list(tmp_path.rglob("*.sqlite"))
    finally:
        private.reset(token)


def test_cache():
    from music_cli.cache import cache, cached, files

    assert cached("key", lambda: b"file") == b"file"
    assert cached("key", lambda: b"new") == b"file"
    cache("clear")
    assert not files()
