"""Decode bounded source windows off the render thread; never fetch a second stream."""

import shutil
import subprocess
import threading
from pathlib import Path

WIDTH = 48
ROWS = 16
FPS = 10
SECONDS = 12
FILTER = "aformat=channel_layouts=mono,aresample=16000,showfreqs=s=48x16:rate=10:win_size=1024:mode=bar:fscale=log:ascale=log:colors=white,format=gray"


def analyze(path: Path, start: int):
    data = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-protocol_whitelist",
            "file,pipe",
            "-ss",
            str(start),
            "-t",
            str(SECONDS),
            "-i",
            str(path.resolve()),
            "-filter_complex",
            "[0:a:0]" + FILTER,
            "-frames:v",
            str(SECONDS * FPS),
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        capture_output=True,
        timeout=8,
        check=True,
    ).stdout
    size = WIDTH * ROWS
    return [data[i : i + size] for i in range(0, len(data) - size + 1, size)]


def bars(frame: bytes, width: int):
    heights = [max(0, sum(b > 100 for b in frame[i::WIDTH]) - 1) for i in range(WIDTH)]
    n = min(width, WIDTH)
    return "".join(
        " ▁▂▃▄▅▆▇█"[round(max(heights[i * WIDTH // n : (i + 1) * WIDTH // n]) * 8 / (ROWS - 1))]
        for i in range(n)
    )


class Spectrum:
    def __init__(self, path: Path):
        self.path = path
        self.windows: dict[int, list[bytes]] = {}
        self.pending = False
        self.failed = False

    def load(self, start):
        try:
            self.windows[start] = analyze(self.path, start)
            if len(self.windows) > 2:
                self.windows.pop(next(iter(self.windows)))
        except (OSError, subprocess.SubprocessError):
            self.failed = True
        finally:
            self.pending = False

    def line(self, position, width):
        if self.failed:
            return "Spectrum unavailable"
        start = int(position // SECONDS) * SECONDS
        frames = self.windows.get(start)
        if not self.pending:
            target = start if frames is None else start + SECONDS
            if target not in self.windows and (
                frames is None or position - start > SECONDS - 2
            ):
                self.pending = True
                threading.Thread(target=self.load, args=(target,), daemon=True).start()
        if frames is None:
            return "Analyzing audio…"
        if not frames:
            return ""
        return bars(frames[min(len(frames) - 1, max(0, int((position - start) * FPS)))], width)


def toggle(t, state):
    if state.values.pop("spectrum", None):
        return
    if not t.id.startswith("local:") or not shutil.which("ffmpeg"):
        state.values["spectrum"] = "Spectrum needs a local file and FFmpeg"
    else:
        state.values["spectrum"] = Spectrum(Path(t.id.removeprefix("local:")))
