import shutil

from prompt_toolkit.utils import get_cwidth

from .audio import describe
from .equalizer import label
from .state import State


def clock(seconds):
    m, s = divmod(int(seconds or 0), 60)
    return f"{m}:{s:02}"


def clip(value, width):
    value = "".join(c if c.isprintable() else " " for c in str(value))
    if width <= 0:
        return ""
    if get_cwidth(value) <= width:
        return value
    end = 0
    for i, c in enumerate(value):
        end += get_cwidth(c)
        if end >= width:
            return value[:i] + "…"
    return value


def lyric_rows(t, m, state, q, width):
    """Reserve one row for playback, dropping optional fields before the title."""
    v = state.values
    pos = v.get("time-pos") or 0
    duration = v.get("duration") or t.duration
    lyrics = v["lyrics"]
    words = lyrics if isinstance(lyrics, str) else lyrics.current(pos)
    status = state.status
    elapsed = clock(pos)
    timing = elapsed + "/" + (clock(duration) if duration else "LIVE")
    volume = "Muted" if v.get("mute") else f"{v.get('volume') or 0:.0f}%"
    info = [timing]
    optional = [volume, "EQ " + label(v.get("eq", "flat"))]
    if q and len(q.tracks) > 1:
        optional.append(f"{q.index + 1}/{len(q.tracks)}")
    if v.get("message"):
        optional.insert(0, v["message"])
    if v.get("favorite"):
        optional.insert(0, v["favorite"].strip(" ·"))
    optional.extend([m.codec.upper(), "h help", "q quit"])
    name = " — ".join(filter(None, [t.title, t.artist]))
    room = min(24, get_cwidth(name))
    for field in optional:
        if get_cwidth(" · ".join([status, "", *info, field])) + room <= width:
            info.append(field)
    suffix = " · ".join(info)
    space = width - get_cwidth(status + " ·  · " + suffix)
    if space < 3:
        summary = f"{status} {elapsed}"
    else:
        summary = f"{status} · {clip(name, space)} · {suffix}"
    return clip("♪ " + (words or "…"), width), clip(summary, width)


def render(t, m, state: State, q=None, width=None):
    width = width or shutil.get_terminal_size().columns
    if state.values.get("lyrics") and not state.help:
        return "\n".join(lyric_rows(t, m, state, q, width))
    v = state.values
    pos = v.get("time-pos") or 0
    duration = v.get("duration") or t.duration
    length = max(1, min(48, width - 22))
    fill = min(length, int(length * pos / duration)) if duration else 0
    bar = "━" * fill + "─" * (length - fill)
    volume = "Muted" if v.get("mute") else f"{v.get('volume') or 0:.0f}%"
    return f"{state.status}   {t.label()}\n{describe(m)}   {volume}\n{clock(pos)} {bar} {clock(duration) if duration else 'LIVE'}"
