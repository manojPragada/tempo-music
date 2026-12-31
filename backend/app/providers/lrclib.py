"""LRCLIB adapter: free synced + plain lyrics (used from Phase 7)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.config import Settings, get_settings
from app.providers.httpbase import JsonHttpProvider


@dataclass
class Lyrics:
    synced: str | None
    plain: str | None

    @property
    def has_any(self) -> bool:
        return bool(self.synced or self.plain)


class LrclibProvider(JsonHttpProvider):
    name = "lrclib"

    def __init__(self, settings: Settings | None = None) -> None:
        s = settings or get_settings()
        super().__init__(
            rps=2.0,
            base_url=s.lrclib_base,
            user_agent=s.lrclib_user_agent,
        )

    async def get_lyrics(
        self,
        artist: str,
        title: str,
        *,
        album: str | None = None,
        duration_s: int | None = None,
    ) -> Lyrics | None:
        params: dict[str, Any] = {"artist_name": artist, "track_name": title}
        if album:
            params["album_name"] = album
        if duration_s:
            params["duration"] = duration_s
        data = await self.get_json("/get", params=params, label="lyrics.get")
        if not isinstance(data, dict):
            return None
        lyrics = Lyrics(synced=data.get("syncedLyrics"), plain=data.get("plainLyrics"))
        return lyrics if lyrics.has_any else None


_instance: LrclibProvider | None = None


def get_lrclib() -> LrclibProvider:
    global _instance
    if _instance is None:
        _instance = LrclibProvider()
    return _instance
