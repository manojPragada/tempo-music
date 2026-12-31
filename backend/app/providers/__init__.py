"""Provider selection for search/suggestions.

The active provider is chosen by ``PRIMARY_PROVIDER`` (``ytmusic`` | ``ytdata``).
``ytmusic`` is the unofficial, no-quota default; ``ytdata`` is the official
YouTube Data API v3 (works from cloud IPs, metered by quota). Both satisfy the
:class:`SearchProvider` protocol, so the search service is provider-agnostic.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Protocol

from app.config import get_settings
from app.providers.ytdata import YtDataProvider
from app.providers.ytmusic import SearchItem, YtMusicProvider


class SearchProvider(Protocol):
    name: str

    @property
    def degraded(self) -> bool: ...

    async def search(
        self, query: str, *, filter: str = "all", limit: int = 20
    ) -> list[SearchItem]: ...

    async def suggestions(self, query: str) -> list[str]: ...


@lru_cache(maxsize=2)
def _provider_for(name: str) -> SearchProvider:
    if name == "ytdata":
        return YtDataProvider()
    return YtMusicProvider()


def get_search_provider() -> SearchProvider:
    """Return the configured search provider (cached per provider name)."""
    return _provider_for(get_settings().primary_provider.lower())


__all__ = ["SearchProvider", "get_search_provider"]
