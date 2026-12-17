import re

from .errors import MusicError
from .models import Media, Track


class Provider:
    name = ""
    capabilities: frozenset[str] = frozenset()

    async def search(self, query: str, limit: int, kind: str) -> list[Track]:
        raise NotImplementedError

    async def get(self, key: str) -> Track:
        raise NotImplementedError

    async def formats(self, t: Track, download: bool = False) -> list[Media]:
        return []


BUILTINS = {"local", "archive", "jamendo", "ytmusic", "audius", "subsonic"}
CAPABILITIES = {"track", "album", "video", "play", "download"}


class Registry(dict[str, Provider]):
    def add(self, provider: Provider):
        if not re.fullmatch(r"[a-z][a-z0-9_-]{1,31}", provider.name):
            raise MusicError("Invalid provider name.")
        if provider.name in self:
            raise MusicError(f"Duplicate provider: {provider.name}")
        if not provider.capabilities or not provider.capabilities <= CAPABILITIES:
            raise MusicError("Invalid provider capabilities.")
        self[provider.name] = provider

    def source(self, key: str) -> Provider:
        name = key.partition(":")[0]
        if name not in self:
            raise MusicError(f"Provider {name} is not enabled. Check music doctor.")
        return self[name]
