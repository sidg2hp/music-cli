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
