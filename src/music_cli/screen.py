"""Full-screen presentation for the existing playback event loop."""

import os
from contextvars import ContextVar

from prompt_toolkit.formatted_text import FormattedText

from .audio import describe
from .config import settings
from .view import clip, clock, lyric_rows

full = ContextVar("full", default=False)
ACCENT = "fg:#65e4c5 bold"
DIM = "fg:#92a5bc"
TITLE = "fg:#f8fbff bold"
BASE = "bg:#101621 fg:#e0e9f4"
PALETTES = {
    "night": (BASE, ACCENT, DIM, TITLE),
    "ember": ("bg:#231818 fg:#ffe4d4", "fg:#ffae67 bold", "fg:#e8b69c", "fg:#fff3da bold"),
    "paper": ("bg:#f6f1e6 fg:#252333", "fg:#005f61 bold", "fg:#514c61", "fg:#191726 bold"),
    "mono": ("", "bold", "", "bold"),
}


ASCII = str.maketrans("—♪━─▶·←→↑↓…▁▂▃▄▅▆▇█", "-*#->-<>^v.12345678")


def theme():
    cfg = settings()
    return "mono" if "NO_COLOR" in os.environ or not cfg.colors else cfg.interface.theme


def frame(t, m, state, q, width, height):
    v = state.values
    _, accent, dim, title = PALETTES[v.get("theme", "night")]
    pos = v.get("time-pos") or 0
    duration = v.get("duration") or t.duration
    vol = "muted" if v.get("mute") else f"{v.get('volume') or 0:.0f}%"
    margin = "  " if width >= 40 else ""
    inner = max(1, width - 2 * len(margin))
    art = v.get("art") if width >= 64 and height >= 20 and not state.help else None
    plain = v.get("ascii", False)
    if plain or v.get("theme") == "mono":
        art = None
    if v.get("lyrics") and not state.help:
        words, details = lyric_rows(t, m, state, q, inner)
        if plain:
            words, details = words.translate(ASCII), details.translate(ASCII)
        lyric_view = FormattedText([(title, margin + words)])
        if height > 1:
            lyric_view.append((accent, "\n" + margin + details))
            lyric_view.append(("", "\n" * (height - 2)))
        return lyric_view
    if art:
        inner -= 23
    rows = []

    def line(text="", style=""):
        value = clip(text, inner)
        if plain:
            value = value.translate(ASCII)
        rows.append([(style, margin + value)])

    line(
        f"music-cli    /    {state.status.upper()}    ·    {vol}    ·    EQ {v.get('eq', 'flat')}",
        accent,
    )
    if height >= 15:
        line()
    line(t.title, title)
    line("  ·  ".join(filter(None, [t.artist, t.album, t.year])), dim)
    if height >= 13:
        line(t.id.partition(":")[0] + "   /   " + describe(m), dim)
    if height >= 15:
        line()
    total = clock(duration) if duration else "LIVE"
    length = max(1, inner - len(clock(pos)) - len(total) - 4)
    filled = max(0, min(length, int(length * pos / duration))) if duration else 0
    line(f"{clock(pos)}  " + ("━" * filled + "─" * (length - filled)) + f"  {total}", accent)
    spectrum = v.get("spectrum")
    if spectrum and height >= 12:
        line(spectrum if isinstance(spectrum, str) else spectrum.line(pos, inner), accent)
    if v.get("message"):
        line(v["message"], accent)
    if v.get("favorite"):
        line(v["favorite"], accent)
    if art:
        while len(rows) < len(art) + 2:
            line()
        for i, strip in enumerate(art, 2):
            style, text = rows[i][0]
            rows[i] = [("", margin), *strip, ("", "   "), (style, text[len(margin) :])]
        inner += 23
    if state.help:
        for help_line in (
            "Space   Pause / play     ← →   Seek 5s     Shift 30s",
            "↑ ↓     Volume           m     Mute",
            "n / p   Next / previous  s     Shuffle",
            "A       Whole album      M     Mix",
            "a       Add a song       Tab   Edit queue",
            "f       Favorite         d     Export",
            "x       Spectrum         e / E Cycle / pick EQ",
            "l       Lyrics           v     Video",
            "r       Repeat           Esc   Back",
        ):
            line(help_line)
    elif q and height - len(rows) >= 4:
        line()
        line(
            f"QUEUE    {q.index + 1}/{len(q.tracks)}    ·    repeat {q.repeat}"
            + ("    ·    shuffle" if q.original is not None else ""),
            accent,
        )
        slots = max(1, height - len(rows) - 2)
        first = max(0, min(q.index - 1, len(q.tracks) - slots))
        for i, item in enumerate(q.tracks[first : first + slots], first):
            line(
                ("▶ " if i == q.index else "  ")
                + f"{i + 1:02}   {item.title}    {item.artist}",
                title if i == q.index else dim,
            )
    footer = "q quit · h help · Space play/pause · Tab queue · A album · M mix · l lyrics"
    rows = rows[: max(0, height - 1)]
    while len(rows) < height - 1:
        line()
    line(footer, dim)
    parts = FormattedText()
    for i, row in enumerate(rows):
        if i:
            parts.append(("", "\n"))
        parts.extend(row)
    return parts
