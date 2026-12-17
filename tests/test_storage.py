from music_cli.storage import database


def test_schema():
    for _ in range(2):
        with database() as db:
            assert db.execute("pragma user_version").fetchone()[0] == 1
