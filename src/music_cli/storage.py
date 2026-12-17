import json as js
import sqlite3
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Annotated

import typer

from .config import settings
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


private = ContextVar("private", default=False)


def recording():
    return not private.get() and settings().save_history


def record(t, pos):
    if recording():
        with database() as db:
            db.execute(
                "INSERT INTO play_history (id,label,position) VALUES(?,?,?)",
                (t.id, t.label(), pos),
            )


def history(
    action: Annotated[str, typer.Argument()] = "list",
    limit: int = typer.Option(20, min=1, max=500),
    json: bool = False,
):
    """Browse recent plays or clear listening records."""
    with database() as db:
        if action == "clear":
            if typer.confirm("Delete history and saved session?"):
                db.execute("DELETE FROM play_history")
                db.execute("DELETE FROM sessions")
            return
        if action != "list":
            raise MusicError("Use history or history clear.")
        rows = [
            dict(r)
            for r in db.execute(
                "SELECT * FROM play_history ORDER BY rowid DESC LIMIT ?", (limit,)
            )
        ]
        typer.echo(
            js.dumps(rows)
            if json
            else "\n".join(f"{r['played']}   {r['label']}   {r['id']}" for r in rows)
        )


def checkpoint(q):
    if not recording() or not settings().playback.resume:
        return
    from dataclasses import asdict

    with database() as db:
        db.execute("INSERT OR REPLACE INTO sessions VALUES(1,?)", (js.dumps(asdict(q)),))


def restore():
    from .models import Track
    from .queueing import Queue

    with database() as db:
        row = db.execute("SELECT payload FROM sessions WHERE id=1").fetchone()
    if not row:
        raise MusicError("No saved session.")
    data = js.loads(row[0])
    tracks = [Track(**item) for item in data.pop("tracks")]
    original = data.pop("original")
    q = Queue(tracks, **data)
    if original:
        remaining = tracks.copy()
        q.original = []
        for item in original:
            i = next(i for i, t in enumerate(remaining) if t.id == item["id"])
            q.original.append(remaining.pop(i))
    return q


def resume():
    """Continue the last saved queue."""
    from .discovery import registry
    from .playback import run_queue

    q = restore()
    run_queue(registry(), q.tracks, q.quality, session=q)


def favorite(t):
    with database() as db:
        if db.execute("DELETE FROM favorites WHERE id=?", (t.id,)).rowcount:
            return "Removed"
        db.execute("INSERT INTO favorites VALUES(?,?)", (t.id, t.label()))
        return "Saved"


def favorites(
    action: Annotated[str, typer.Argument()] = "list",
    key: Annotated[str, typer.Argument()] = "",
):
    """List favorites, add ID or remove ID."""
    import asyncio

    from .discovery import registry

    with database() as db:
        if action == "list":
            for r in db.execute("SELECT * FROM favorites ORDER BY label"):
                typer.echo(f"{r['label']}   {r['id']}")
        elif action == "remove" and key:
            db.execute("DELETE FROM favorites WHERE id=?", (key,))
        elif action == "add" and key:
            t = asyncio.run(registry().source(key).get(key))
            db.execute("INSERT OR IGNORE INTO favorites VALUES(?,?)", (t.id, t.label()))
        else:
            raise MusicError("Use favorites [add ID | remove ID].")


def stats(
    month: bool = False, limit: int = typer.Option(10, min=1, max=100), json: bool = False
):
    """Count history entries, optionally for the current local calendar month."""
    with database() as db:
        where = (
            "WHERE strftime('%Y-%m',played,'localtime')=strftime('%Y-%m','now','localtime')"
            if month
            else ""
        )
        count, distinct = db.execute(
            "SELECT count(*),count(distinct id) FROM play_history " + where
        ).fetchone()
        rows = db.execute(
            "SELECT id,max(label) AS label,count(*) AS plays FROM play_history "
            + where
            + " GROUP BY id ORDER BY plays DESC,label,id LIMIT ?",
            (limit,),
        )
        top = [dict(row) for row in rows]
    if json:
        typer.echo(js.dumps({"plays": count, "recordings": distinct, "top": top}))
        return
    typer.echo(f"{count} plays · {distinct} recordings")
    for row in top:
        typer.echo(f"{row['plays']:>4}  {row['label']}")
