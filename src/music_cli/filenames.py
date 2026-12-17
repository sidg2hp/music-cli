import re
from pathlib import Path

from .errors import MusicError


def safe(text):
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", text).strip(" .")
    name = name.encode("utf8")[:130].decode("utf8", "ignore").rstrip(" .") or "Unknown"
    return "_" + name if re.match(r"(?i)^(con|prn|aux|nul|com\d|lpt\d)(\.|$)", name) else name


def target(root, t, ext):
    base = Path(root).expanduser().resolve()
    prefix = (f"{t.disc:02}-" if t.disc > 1 else "") + (f"{t.number:02} - " if t.number else "")
    path = base / safe(t.artist) / safe(t.album) / (prefix + safe(t.title) + "." + safe(ext))
    if not path.resolve().is_relative_to(base):
        raise MusicError("Unsafe output path.")
    return path
