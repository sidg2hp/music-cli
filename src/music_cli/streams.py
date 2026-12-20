"""Resolve ephemeral public streams only when the selected recording is played."""

import json
import re
import subprocess
import sys
import threading
import time
from contextlib import contextmanager

from .errors import MusicError
from .models import Media
from .remote import startup_timeout


def command(video_id: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
        raise MusicError("Invalid YouTube recording ID.")
    return [
        sys.executable,
        "-m",
        "yt_dlp",
        "--ignore-config",
        "--no-playlist",
        "--js-runtimes",
        "node",
        "--socket-timeout",
        "10",
        "--retries",
        "1",
        "--dump-single-json",
        "https://www.youtube.com/watch?v=" + video_id,
    ]


def resolve(video_id: str):
    try:
        result = subprocess.run(
            command(video_id),
            capture_output=True,
            check=True,
            timeout=startup_timeout(45),
        )
        return parse(video_id, result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        raise MusicError(
            "Public stream unavailable. Check music doctor or try another release."
        ) from None


def parse(video_id, stdout):
    data = json.loads(stdout)
    if data.get("id") != video_id or data.get("is_live"):
        raise MusicError("Expected a public recording.")
    return data.get("formats") or []


def variants(rows, video=False):
    found = []
    for row in reversed(rows):
        if (
            row.get("has_drm")
            or row.get("protocol") != "https"
            or not (row.get("url") or "").startswith("https://")
            or row.get("acodec") in (None, "none", "unknown")
            or (row.get("vcodec") != "none") != video
        ):
            continue
        codec = row["acodec"].split(".")[0]
        found.append(
            Media(
                "aac" if codec == "mp4a" else codec,
                row["url"],
                kbps=round(row.get("abr") or 0),
                rate=int(row.get("asr") or 0),
                channels=int(row.get("audio_channels") or 0),
                height=int(row.get("height") or 0) if video else 0,
                estimated=True,
                format_id=str(row.get("format_id") or ""),
                ext=row.get("ext") or "",
                user_agent=(row.get("http_headers") or {}).get("User-Agent", ""),
            )
        )
    if not found:
        raise MusicError(
            "No compatible public stream. Try another release or check music doctor."
        )
    return found


def selected_format(uid: str, media: Media) -> bytes:
    # A single resolved HTTPS variant. Omit webpage_url to prevent implicit
    # re-extraction by yt-dlp. The queue owns the one permitted fresh retry.
    row = {
        "format_id": media.format_id,
        "url": media.url,
        "protocol": "https",
        "ext": media.ext,
        "acodec": media.codec,
        "vcodec": "none",
        "http_headers": {"User-Agent": media.user_agent} if media.user_agent else {},
    }
    return json.dumps(
        {
            "id": uid,
            "title": uid,
            "formats": [row],
            "extractor": "youtube",
            "extractor_key": "Youtube",
        }
    ).encode()


def _send_selection(stream, payload):
    try:
        with stream:
            stream.write(payload)
    except OSError:
        # An early exit closes stdout too. mpv reports the failed start.
        pass


@contextmanager
def audio_pipe(track, media, *, reuse=False):
    if not re.fullmatch(r"[0-9A-Za-z_-]+", media.format_id):
        raise MusicError("Missing stream format ID.")
    uid = track.id.removeprefix("ytmusic:track:")
    args = command(uid)
    args[args.index("--dump-single-json") : -1] = [
        "--quiet",
        "--no-progress",
        "-f",
        media.format_id,
        "-o",
        "-",
    ]
    if reuse:
        args[-1:] = ["--load-info-json", "-"]
    proc = subprocess.Popen(
        args,
        stdin=subprocess.PIPE if reuse else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
    )
    writer = None
    try:
        if reuse:
            # Let mpv and keyboard handling start even if the child stalls reading stdin.
            writer = threading.Thread(
                target=_send_selection,
                args=(proc.stdin, selected_format(uid, media)),
                daemon=True,
            )
            writer.start()
        yield proc.stdout
    finally:
        if proc.stdout:
            proc.stdout.close()
        if proc.poll() is None:
            proc.terminate()
            try:
                proc.wait(timeout=3)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()
        if writer:
            writer.join(timeout=1)


class Preload:
    """One short-lived, cancellable lookup per queue. Never persist signed URLs."""

    def __init__(self):
        self.key = ""
        self.process: subprocess.Popen[bytes] | None = None
        self.started = 0.0
        self.worker: threading.Thread | None = None
        self.media: list[Media] = []

    def clear(self):
        proc = self.process
        if proc and proc.poll() is None:
            proc.kill()
        if self.worker:
            self.worker.join()
        self.worker = None
        self.process = None
        self.key = ""
        self.media = []

    def begin(self, key):
        if key == self.key:
            return
        self.clear()
        uid = key.removeprefix("ytmusic:track:")
        try:
            proc = subprocess.Popen(
                command(uid),
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, MusicError):
            return
        self.key = key
        self.started = time.monotonic()
        self.process = proc

        def run():
            try:
                output, _ = proc.communicate(timeout=45)
                if proc.returncode == 0:
                    self.media = variants(parse(uid, output))
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.communicate()
            except (MusicError, OSError, ValueError, TypeError, KeyError):
                pass  # Fall back to normal resolution on demand.

        self.worker = threading.Thread(target=run, daemon=True)
        self.worker.start()

    def take(self, key):
        if key != self.key or time.monotonic() - self.started > 600 or not self.worker:
            self.clear()
            return []
        self.worker.join(timeout=startup_timeout(45))
        if self.worker.is_alive():
            self.clear()
            return []
        media = self.media
        self.clear()
        return media
