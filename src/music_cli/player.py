import os
import shutil
import subprocess
import tempfile
import uuid
from pathlib import Path

from .desktop import desktop_args
from .errors import MusicError
from .ipc import IPC


class Player:
    def __init__(self, volume: int, video=False, *, gapless=False, user_agent="", stream=None):
        if not shutil.which("mpv"):
            raise MusicError("Install mpv to play music. See music doctor.")
        self.temp = tempfile.TemporaryDirectory(
            prefix="music-", dir="/tmp" if os.name == "posix" else None
        )
        self.address = (
            r"\\.\pipe\music-" + uuid.uuid4().hex
            if os.name == "nt"
            else str(Path(self.temp.name) / "ipc")
        )
        args = [
            "mpv",
            "--idle=yes",
            "--no-config",
            "--no-terminal",
            "--no-ytdl",
            "--load-unsafe-playlists=no",
            "--no-audio-display",
            f"--volume={volume}",
            "--input-ipc-server=" + self.address,
        ]
        if user_agent:
            args.append("--user-agent=" + user_agent)
        if gapless:
            args.append("--gapless-audio=yes")
        args.extend(desktop_args())
        keys = Path(self.temp.name) / "input.conf"
        keys.write_text(
            "NEXT script-message music-next\nPREV script-message music-previous\nPLAYPAUSE cycle pause\n",
            encoding="utf8",
        )
        args.append("--input-conf=" + str(keys))
        if not video:
            args.append("--vid=no")
        if os.getenv("MUSIC_NULL_AUDIO") == "1":
            args.append("--ao=null")
        self.proc = subprocess.Popen(
            args,
            stdin=stream if stream is not None else subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        try:
            self.ipc = IPC(self.address)
        except (OSError, MusicError):
            self.close()
            raise

    def close(self):
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=2)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait()
        if hasattr(self, "ipc"):
            self.ipc.close()
        self.temp.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
