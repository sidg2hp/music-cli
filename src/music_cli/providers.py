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


class Registry(dict[str, Provider]):
    def add(self, provider: Provider):
        self[provider.name] = provider

    def source(self, key: str) -> Provider:
        name = key.partition(":")[0]
        if name not in self:
            raise MusicError(f"Provider {name} is not enabled. Check music doctor.")
        return self[name]
