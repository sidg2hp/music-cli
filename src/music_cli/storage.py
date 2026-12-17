import sqlite3
from contextlib import contextmanager

from .errors import MusicError
from .paths import folder


@contextmanager
def database():
    db = sqlite3.connect(folder("data") / "music.sqlite")
    db.row_factory = sqlite3.Row
    try:
        with db:
            version = db.execute("PRAGMA user_version").fetchone()[0]
            if version > 1:
                raise MusicError("Database from a newer music-cli. Upgrade first.")
            if version == 0:
                db.executescript("""
                    BEGIN;
                    CREATE TABLE IF NOT EXISTS play_history (id TEXT, label TEXT, played TEXT DEFAULT CURRENT_TIMESTAMP, position REAL);
                    CREATE TABLE IF NOT EXISTS favorites (id TEXT PRIMARY KEY, label TEXT);
                    CREATE TABLE IF NOT EXISTS sessions (id INTEGER PRIMARY KEY, payload TEXT);
                    CREATE TABLE IF NOT EXISTS downloads (id TEXT PRIMARY KEY, path TEXT);
                    PRAGMA user_version=1;
                    COMMIT;
                """)
            yield db
    finally:
        db.close()
