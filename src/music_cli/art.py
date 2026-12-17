"""Small terminal covers using FFmpeg and Unicode half blocks."""

import shutil
import subprocess
import threading
from contextvars import copy_context
from pathlib import Path

SIZE = 20


def blocks(data: bytes):
    if len(data) != SIZE * SIZE * 3:
        return []
    rows = []
    for y in range(0, SIZE, 2):
        row = []
        for x in range(SIZE):
            index = (y * SIZE + x) * 3
            below = index + 3 * SIZE
            row.append(
                (
                    f"fg:#{data[index : index + 3].hex()} bg:#{data[below : below + 3].hex()}",
                    "▀",
                )
            )
        rows.append(row)
    return rows


def artwork(t):
    if not shutil.which("ffmpeg"):
        return []
    payload = None
    if t.id.startswith("local:"):
        path = Path(t.id.removeprefix("local:"))
        path = next(
            (
                p
                for p in (path.with_name("cover.jpg"), path.with_name("cover.png"))
                if p.is_file()
            ),
            path,
        )
        source = str(path.resolve())
    elif t.artwork:
        from .metadata import cover

        pic = cover(t.artwork)
        if not pic:
            return []
        source = "pipe:0"
        payload = pic.data
    else:
        return []
    cmd = [
        "ffmpeg",
        "-nostdin",
        "-v",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        source,
        "-map",
        "0:v:0",
        "-frames:v",
        "1",
        "-vf",
        f"scale={SIZE}:{SIZE}:force_original_aspect_ratio=increase,crop={SIZE}:{SIZE}",
        "-pix_fmt",
        "rgb24",
        "-f",
        "rawvideo",
        "pipe:1",
    ]
    data = subprocess.run(cmd, input=payload, capture_output=True, timeout=4)
    return blocks(data.stdout) if data.returncode == 0 else []


def load_cover(t, state):
    def work():
        try:
            state.values["art"] = artwork(t)
        except Exception:
            return  # A damaged thumbnail must not interrupt playback.

    threading.Thread(target=copy_context().run, args=(work,), daemon=True).start()
