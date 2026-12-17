import json
import os
import queue
import socket
import sys
import threading
import time
from typing import Any

from .errors import MusicError


class IPC:
    def __init__(self, address: str):
        self.events: queue.Queue[dict[str, Any]] = queue.Queue()
        self.stream: Any
        self.sock = None if os.name == "nt" else socket.socket(getattr(socket, "AF_UNIX"))
        for _ in range(100):
            try:
                if self.sock is None:
                    self.stream = open(address, "r+b", buffering=0)
                else:
                    self.sock.connect(address)
                    self.stream = self.sock.makefile("rwb", buffering=0)
                break
            except OSError:
                time.sleep(0.05)
        else:
            raise MusicError("Cannot connect to mpv. Verify mpv with music doctor.")
        self.thread = threading.Thread(target=self.read, daemon=True)
        self.thread.start()

    def chunks(self):
        if sys.platform == "win32":
            import ctypes
            import msvcrt

            handle = ctypes.c_void_p(msvcrt.get_osfhandle(self.stream.fileno()))
            available = ctypes.c_ulong()
            while ctypes.windll.kernel32.PeekNamedPipe(
                handle, None, 0, None, ctypes.byref(available), None
            ):
                if available.value:
                    yield self.stream.read(available.value)
                else:
                    time.sleep(0.015)
        else:
            while line := self.stream.readline():
                yield line

    def read(self):
        try:
            buffer = b""
            for chunk in self.chunks():
                buffer += chunk
                while b"\n" in buffer:
                    line, buffer = buffer.split(b"\n", 1)
                    self.events.put(json.loads(line))
        except (OSError, ValueError):
            pass
        finally:
            self.events.put({"event": "shutdown"})

    def send(self, *command, request_id=0):
        self.stream.write(
            (json.dumps({"command": command, "request_id": request_id}) + "\n").encode()
        )

    def close(self):
        self.thread.join(timeout=1)
        self.stream.close()
        if self.sock:
            self.sock.close()
