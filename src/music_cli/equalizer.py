"""Build mpv filters only from known presets or bounded integer gains."""

from typing import Annotated

import typer

from .config import Playback, settings, write_settings


def curve(bass: int, mid: int, treble: int) -> str:
    gains = (bass, mid, treble)
    if not all(type(g) is int and -12 <= g <= 12 for g in gains):
        raise ValueError("EQ gains must be integers between -12 and 12 dB.")
    filters = [
        f"equalizer=f={hz}:t=q:w=0.8:g={gain}"
        for hz, gain in zip((100, 1000, 8000), gains)
        if gain
    ]
    if not filters:
        return ""
    # Leave headroom for the strongest boost.
    filters.insert(0, f"volume={-max(0, *gains)}dB")
    return "lavfi=[" + ",".join(filters) + "]"


PRESETS = {
    "flat": "",
    "bass-boost": curve(6, 0, 0),
    "balanced": curve(2, 0, 2),
    "treble-boost": curve(0, 0, 5),
    "smooth": curve(2, 1, -3),
    "voice": "lavfi=[volume=-3dB,equalizer=f=2200:t=q:w=1:g=3]",
    "custom": "",
    # Preserve earlier saved profiles and queue checkpoints.
    "bass": "lavfi=[volume=-4dB,equalizer=f=100:t=q:w=0.7:g=4]",
    "bright": "lavfi=[volume=-3dB,equalizer=f=7000:t=q:w=0.8:g=3]",
}
CHOICES = [name for name in PRESETS if name not in ("bass", "bright")]


def label(name):
    return name.replace("-", " ").title()


def graph(name):
    if name == "custom":
        return curve(*settings().playback.eq_gains)
    return PRESETS[name]


def apply(name, state, send, session):
    send("af", "set", graph(name))
    state.values["eq"] = name
    if session:
        session.equalizer = name


def cycle(state, send, session):
    current = state.values.get("eq", "flat")
    index = CHOICES.index(current) if current in CHOICES else -1
    apply(CHOICES[(index + 1) % len(CHOICES)], state, send, session)


Gain = Annotated[int | None, typer.Option(min=-12, max=12, help="Gain in dB.")]


def eq(
    preset: Annotated[str, typer.Argument()] = "",
    bass: Gain = None,
    mid: Gain = None,
    treble: Gain = None,
):
    """List presets or save a default. Try music eq custom --bass 4 --treble -2."""
    cfg = settings(False)
    name = preset.casefold().strip().replace(" ", "-")
    if any(g is not None for g in (bass, mid, treble)):
        if name not in ("", "custom"):
            raise typer.BadParameter("Use custom with gain options.")
        name = "custom"
        cfg.playback.eq_gains = (bass or 0, mid or 0, treble or 0)
    if name in ("", "list"):
        typer.echo(f"Default EQ · {label(cfg.playback.equalizer)}")
        typer.echo("  ".join(CHOICES))
        low, middle, high = cfg.playback.eq_gains
        typer.echo(f"Custom · bass {low:+d} · mid {middle:+d} · treble {high:+d} dB")
        return
    if name not in PRESETS:
        raise typer.BadParameter("Choose " + ", ".join(CHOICES))
    cfg.playback = Playback.model_validate({**cfg.playback.model_dump(), "equalizer": name})
    write_settings(cfg)
    typer.echo(f"Default EQ · {label(name)}")
