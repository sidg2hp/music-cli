"""Detached audio worker. Transfer selected metadata over stdin, never via argv."""

import json
import os
import subprocess
import sys
import time
from contextvars import ContextVar
from dataclasses import asdict
from uuid import UUID, uuid4

from filelock import FileLock, Timeout

from .errors import MusicError
from .models import Track
from .paths import folder
from .storage import private

startup: ContextVar[str | None] = ContextVar("startup", default=None)


def runtime():
    root = folder("state") / "player"
    root.mkdir(mode=0o700, exist_ok=True)
    return root


def launch(tracks: list[Track], quality: str, repeat: str, shuffle: bool):
    if not tracks:
        raise MusicError("Empty queue.")
    if repeat not in ("off", "queue", "track"):
        raise MusicError("Invalid repeat mode.")
    token = uuid4().hex
    payload = {
        "tracks": [asdict(t) for t in tracks],
        "quality": "best" if quality == "ask" else quality,
        "repeat": repeat,
        "shuffle": shuffle,
        "private": private.get(),
        "token": token,
    }
    options: dict = {}
    if os.name == "nt":
        options["creationflags"] = 0x08000000 | 0x00000200
    else:
        options["start_new_session"] = True
    marker = runtime() / token
    proc = subprocess.Popen(
        [sys.executable, "-m", "music_cli.worker"],
        stdin=subprocess.PIPE,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **options,
    )
    try:
        assert proc.stdin
        proc.stdin.write(json.dumps(payload).encode())
        proc.stdin.close()
        end = time.monotonic() + 45
        while not marker.exists():
            code = proc.poll()
            if code is not None:
                if code == 2:
                    raise MusicError(
                        "A background player is already running. Use music stop first."
                    )
                raise MusicError(
                    "Background playback failed. Check the recording, quality and music doctor."
                )
            if time.monotonic() > end:
                proc.terminate()
                raise MusicError("Background player startup timed out.")
            time.sleep(0.05)
        marker.unlink(missing_ok=True)
        return proc.pid
    except BaseException:
        if proc.poll() is None:
            proc.terminate()
        proc.wait(timeout=4)
        raise


def main():
    from .discovery import registry
    from .playback import run_queue
    from .remote import Service

    data = json.load(sys.stdin.buffer)
    private.set(data["private"])
    tracks = [Track(**row) for row in data["tracks"]]
    token = UUID(hex=data["token"]).hex
    try:
        with FileLock(str(runtime() / "worker.lock"), timeout=0), Service():
            startup.set(token)
            run_queue(registry(), tracks, data["quality"], data["repeat"], data["shuffle"])
    except Timeout:
        raise SystemExit(2) from None


if __name__ == "__main__":
    from .worker import main as run_worker

    run_worker()
