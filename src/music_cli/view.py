import shutil

from .audio import describe
from .state import State


def clock(seconds):
    m, s = divmod(int(seconds or 0), 60)
    return f"{m}:{s:02}"


def render(t, m, state: State):
    width = shutil.get_terminal_size().columns
    v = state.values
    pos = v.get("time-pos") or 0
    duration = v.get("duration") or t.duration
    length = max(1, min(48, width - 22))
    fill = min(length, int(length * pos / duration)) if duration else 0
    bar = "━" * fill + "─" * (length - fill)
    volume = "Muted" if v.get("mute") else f"{v.get('volume') or 0:.0f}%"
    lyrics = v.get("lyrics")
    line = lyrics if isinstance(lyrics, str) else lyrics.current(pos) if lyrics else ""
    return (
        f"{state.status}   {t.label()}\n{describe(m)}   {volume}\n{clock(pos)} {bar} {clock(duration) if duration else 'LIVE'}"
        + (f"\n♪ {line}" if line else "")
    )
