"""Optional elapsed startup milestones for one foreground selection."""

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from time import monotonic
from typing import Literal

import typer

Stage = Literal[
    "lookup",
    "resolved",
    "direct",
    "pipe-reuse",
    "pipe-fresh",
    "start-error",
    "playing",
    "failed",
    "stopped",
]


@dataclass
class _Startup:
    start: float
    entries: list[str] = field(default_factory=list)
    done: bool = False


_active: ContextVar[_Startup | None] = ContextVar("startup", default=None)


def mark(stage: Stage) -> None:
    active = _active.get()
    if active is None or active.done:
        return
    active.entries.append(f"{stage} {monotonic() - active.start:.2f}s")
    if stage not in ("playing", "failed", "stopped"):
        return
    # The interactive render callback runs in a copy of the playback context.
    active.done = True
    summary = "Startup · " + " · ".join(active.entries)

    from prompt_toolkit.application import get_app_or_none, run_in_terminal

    def emit():
        typer.echo(summary, err=True)

    app = get_app_or_none()
    if app and app.is_running:
        run_in_terminal(emit)
    else:
        emit()


@contextmanager
def measure(enabled: bool):
    token = _active.set(_Startup(monotonic()) if enabled else None)
    try:
        yield
    except Exception:
        mark("failed")
        raise
    else:
        mark("stopped")
    finally:
        _active.reset(token)
