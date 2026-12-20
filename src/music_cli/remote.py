"""Local JSON control messages, scoped to the current music-cli profile."""

import json
import os
import queue
import secrets
import tempfile
import threading
import time
from contextvars import ContextVar
from multiprocessing import AuthenticationError
from multiprocessing.connection import Client, Listener

from .errors import MusicError
from .worker import runtime


class Service:
    def __init__(self):
        self.startup: str | None = None
        self.start_limit: float | None = None
        self.pending: queue.Queue = queue.Queue()
        self.deadline: float | None = None
        self.key = secrets.token_bytes(32)
        self.listener = Listener(
            family="AF_PIPE" if os.name == "nt" else "AF_UNIX", authkey=self.key
        )
        self.endpoint = runtime() / "endpoint.json"

    def __enter__(self):
        with tempfile.NamedTemporaryFile("w", dir=runtime(), delete=False) as f:
            json.dump({"address": self.listener.address, "key": self.key.hex()}, f)
        os.replace(f.name, self.endpoint)
        self.token = service.set(self)
        threading.Thread(target=self.receive, daemon=True).start()
        return self

    def __exit__(self, *args):
        service.reset(self.token)
        self.endpoint.unlink(missing_ok=True)
        self.listener.close()

    def receive(self):
        while True:
            try:
                with self.listener.accept() as conn:
                    if not conn.poll(2):
                        continue
                    request = json.loads(conn.recv_bytes(2048))
                    if not isinstance(request, dict):
                        continue
                    reply: queue.Queue = queue.Queue()
                    self.pending.put((request, reply, time.monotonic() + 3))
                    conn.send_bytes(json.dumps(reply.get(timeout=3)).encode())
            except AuthenticationError:
                continue
            except (EOFError, OSError, ValueError, queue.Empty):
                if not self.endpoint.exists():
                    return

    def poll(self, state, track, send):
        if self.start_limit is not None and time.monotonic() >= self.start_limit:
            state.outcome = "quit"
            return
        if self.deadline is not None and time.monotonic() >= self.deadline:
            state.outcome = "quit"
            return
        try:
            request, reply, limit = self.pending.get_nowait()
        except queue.Empty:
            return
        if time.monotonic() > limit:
            return
        action = request.get("action")
        value = request.get("value")
        if action in ("pause", "unpause"):
            send("set_property", "pause", action == "pause")
        elif action == "toggle":
            send("cycle", "pause")
        elif action == "volume" and isinstance(value, int) and 0 <= value <= 100:
            send("set_property", "volume", value)
        elif action in ("next", "previous", "stop"):
            state.outcome = "quit" if action == "stop" else action
        elif action == "sleep" and isinstance(value, int) and 0 <= value <= 86400:
            self.deadline = time.monotonic() + value if value else None
        elif action != "now":
            reply.put({"error": "Unsupported command or value."})
            return
        reply.put(
            {
                "title": track.title,
                "sleep_seconds": round(self.deadline - time.monotonic())
                if self.deadline
                else None,
                "artist": track.artist,
                "status": state.status,
                "volume": state.values.get("volume"),
                "position": state.values.get("time-pos") or 0,
                "duration": state.values.get("duration") or track.duration,
            }
        )


service: ContextVar[Service | None] = ContextVar("service", default=None)


def startup_timeout(maximum: float) -> float:
    """Leave the worker time to reap children before the launcher gives up."""
    server = service.get()
    if server is None or server.start_limit is None:
        return maximum
    remaining = server.start_limit - time.monotonic()
    if remaining <= 0:
        raise MusicError("Background player startup timed out.")
    return min(maximum, remaining)


def request(action, value=None):
    try:
        data = json.loads((runtime() / "endpoint.json").read_text())
        with Client(data["address"], authkey=bytes.fromhex(data["key"])) as conn:
            conn.send_bytes(json.dumps({"action": action, "value": value}).encode())
            if not conn.poll(4):
                raise MusicError("Player busy. Try again.")
            result = json.loads(conn.recv_bytes(65536))
    except (OSError, ValueError, KeyError, EOFError, AuthenticationError) as exc:
        raise MusicError(
            "No responsive background player. Start music play QUERY --background."
        ) from exc
    if "error" in result:
        raise MusicError(result["error"])
    return result
