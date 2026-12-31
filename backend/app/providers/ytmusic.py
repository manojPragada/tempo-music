"""YouTube Music adapter (unofficial ``ytmusicapi``).

``ytmusicapi`` is synchronous, so every call runs in a worker thread with a
capacity limiter (max 2 concurrent). Unauthenticated access is enough for search
and suggestions; an optional auth file enables library/history later.
"""

from __future__ import annotations

import functools
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import anyio
from ytmusicapi import YTMusic

from app.config import get_settings
from app.providers.base import Provider, RetryableError

_FILTER_MAP: dict[str, str | None] = {
    "all": None,
    "songs": "songs",
    "videos": "videos",
    "albums": "albums",
    "artists": "artists",
    "playlists": "community_playlists",
}

# Only two concurrent calls into ytmusicapi (§6.1).
_capacity = anyio.CapacityLimiter(2)


@dataclass
class SearchItem:
    type: str  # song|video|album|artist|playlist
    title: str
    artists: list[dict[str, str | None]] = field(default_factory=list)
    album: dict[str, str | None] | None = None
    video_id: str | None = None
    browse_id: str | None = None
    playlist_id: str | None = None
    duration_ms: int | None = None
    thumbnail: str | None = None
    year: int | None = None


def _best_thumbnail(thumbs: list[dict[str, Any]] | None) -> str | None:
    if not thumbs:
        return None
    return max(thumbs, key=lambda t: t.get("width", 0)).get("url")


def _parse_item(raw: dict[str, Any]) -> SearchItem | None:
    rtype = raw.get("resultType")
    if rtype not in {"song", "video", "album", "artist", "playlist"}:
        return None
    artists = [
        {"name": a.get("name"), "id": a.get("id")}
        for a in (raw.get("artists") or [])
        if a.get("name")
    ]
    album_raw = raw.get("album")
    album = (
        {"name": album_raw.get("name"), "id": album_raw.get("id")}
        if isinstance(album_raw, dict)
        else None
    )
    duration_s = raw.get("duration_seconds")
    title = raw.get("title") or raw.get("artist") or ""
    if rtype == "artist":
        title = raw.get("artist") or title
    return SearchItem(
        type=rtype,
        title=title,
        artists=artists,
        album=album,
        video_id=raw.get("videoId"),
        browse_id=raw.get("browseId"),
        playlist_id=raw.get("playlistId"),
        duration_ms=int(duration_s) * 1000 if duration_s else None,
        thumbnail=_best_thumbnail(raw.get("thumbnails")),
        year=int(raw["year"]) if str(raw.get("year", "")).isdigit() else None,
    )


class YtMusicProvider(Provider):
    name = "ytmusic"

    def __init__(self) -> None:
        settings = get_settings()
        super().__init__(rps=settings.rate_ytmusic_rps)
        self._client: YTMusic | None = None

    def _get_client(self) -> YTMusic:
        if self._client is None:
            auth_file = get_settings().ytmusic_auth_file
            if auth_file and Path(auth_file).exists():
                self._client = YTMusic(auth_file)
            else:
                self._client = YTMusic()
        return self._client

    async def _run_sync(self, func: Any, *args: Any, **kwargs: Any) -> Any:
        async def runner() -> Any:
            try:
                return await anyio.to_thread.run_sync(
                    functools.partial(func, *args, **kwargs), limiter=_capacity
                )
            except Exception as exc:  # treat as transient; breaker handles persistence
                raise RetryableError(str(exc)) from exc

        return await runner()

    async def search(
        self, query: str, *, filter: str = "all", limit: int = 20
    ) -> list[SearchItem]:
        yt_filter = _FILTER_MAP.get(filter)
        raw = await self.call(
            lambda: self._run_sync(
                self._get_client().search, query, filter=yt_filter, limit=limit
            ),
            label=f"search:{filter}",
        )
        items = [_parse_item(r) for r in (raw or [])]
        return [i for i in items if i is not None]

    async def suggestions(self, query: str) -> list[str]:
        raw = await self.call(
            lambda: self._run_sync(self._get_client().get_search_suggestions, query),
            label="suggest",
        )
        return [s for s in (raw or []) if isinstance(s, str)]


@functools.lru_cache
def get_ytmusic() -> YtMusicProvider:
    return YtMusicProvider()
