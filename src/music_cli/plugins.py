"""Opt-in provider factories from packages installed alongside music-cli."""

from importlib.metadata import entry_points

from .providers import BUILTINS, Provider, Registry
from .ui import notice


def register(sources: Registry, enabled: list[str]):
    if not enabled:
        return
    entries = entry_points(group="music_cli.providers")
    for name in dict.fromkeys(enabled):
        if name in BUILTINS or name in sources:
            notice(f"Reserved provider name: {name}", True)
            continue
        matches = [ep for ep in entries if ep.name == name]
        if len(matches) != 1:
            notice(f"Expected one installed provider named {name}.", True)
            continue
        try:
            provider = matches[0].load()()
            if not isinstance(provider, Provider) or provider.name != name:
                raise ValueError
            sources.add(provider)
        except Exception:  # noqa: BLE001 - isolate plugin initialization and omit sensitive details
            notice(f"Could not load provider {name}.", True)
