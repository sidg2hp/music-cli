import pytest
from prompt_toolkit.formatted_text import fragment_list_to_text
from prompt_toolkit.utils import get_cwidth

from music_cli.models import Media, Track
from music_cli.queueing import Queue
from music_cli.screen import frame, full
from music_cli.state import State


@pytest.mark.parametrize("width,height", [(18, 5), (38, 10), (62, 17), (100, 30)])
def test_viewport(width, height):
    t = Track("local:1", "青空" * 70 + "\x1b", "Composer", duration=150)
    q = Queue([t] * 60, 30)
    s = State({"volume": 44, "time-pos": 65}, loaded=True)
    for help_open in (False, True):
        s.help = help_open
        text = fragment_list_to_text(frame(t, Media("flac", ""), s, q, width, height))
        assert len(text.split("\n")) == height and "\x1b" not in text
        assert max(map(get_cwidth, text.splitlines())) <= width
        assert "q quit" in text
        if height > 12 and not help_open:
            assert "31/60" in text


def test_tui_scope(monkeypatch):
    from music_cli.__main__ import tui

    seen = []
    monkeypatch.setattr(
        "music_cli.__main__.play", lambda query, **kw: seen.append((query, full.get()))
    )
    tui("Title")
    assert seen == [("Title", True)] and not full.get()
