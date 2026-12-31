"""YouTube Data API v3 adapter (official).

Unlike the unofficial ``ytmusicapi`` — which YouTube silently blocks from
datacenter IPs — the Data API is designed for server use and works from any
host, gated by a free API key + daily quota instead of by IP. ``search.list``
costs 100 units and ``videos.list`` 1 unit, so the 10k-units/day free tier
allows roughly 100 searches/day. Playback is the IFrame (no quota), and
recommendations/enrichment use other providers, so this adapter only needs to
cover search + suggestions.
"""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.config import get_settings
from app.providers.base import ProviderError
from app.providers.httpbase import JsonHttpProvider
from app.providers.ytmusic import SearchItem

_API_BASE = "https://www.googleapis.com/youtube/v3"
_SUGGEST_URL = "https://suggestqueries.google.com/complete/search"
_USER_AGENT = "Tempo/0.1 (+https://tempo.saidevspace.ca)"

# App search filter -> Data API search "type".
_TYPE_MAP: dict[str, str] = {
    "all": "video",
    "songs": "video",
    "videos": "video",
    "artists": "channel",
}

_DUR_RE = re.compile(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?")
# Trailing "(Official Video)" / "[Lyrics]" / "(Audio)" etc. — stripped for display.
_SUFFIX_RE = re.compile(
    r"\s*[\(\[][^\)\]]*\b(?:official|lyric|lyrics|audio|video|visualizer|mv|hd|4k)\b"
    r"[^\)\]]*[\)\]]\s*$",
    re.IGNORECASE,
)


def _iso8601_to_ms(value: str | None) -> int | None:
    if not value:
        return None
    m = _DUR_RE.fullmatch(value)
    if m is None:
        return None
    hours, minutes, seconds = (int(x) if x else 0 for x in m.groups())
    total = (hours * 3600 + minutes * 60 + seconds) * 1000
    return total or None


def _best_thumbnail(thumbs: dict[str, Any] | None) -> str | None:
    """Data API thumbnails are a dict keyed by size; pick the widest."""
    if not thumbs:
        return None
    best: dict[str, Any] | None = None
    for t in thumbs.values():
        if isinstance(t, dict) and (best is None or t.get("width", 0) > best.get("width", 0)):
            best = t
    return best.get("url") if best else None


def _clean_title(title: str) -> str:
    prev = ""
    out = title.strip()
    while out and out != prev:
        prev = out
        out = _SUFFIX_RE.sub("", out).strip()
    return out or title.strip()


def _video_id(raw: dict[str, Any]) -> str | None:
    rid = raw.get("id")
    if isinstance(rid, dict):
        vid = rid.get("videoId")
        return vid if isinstance(vid, str) else None
    return None


def _channel_id(raw: dict[str, Any]) -> str | None:
    rid = raw.get("id")
    if isinstance(rid, dict):
        cid = rid.get("channelId")
        if isinstance(cid, str):
            return cid
    sn = raw.get("snippet") or {}
    cid = sn.get("channelId")
    return cid if isinstance(cid, str) else None


class YtDataProvider(JsonHttpProvider):
    """Search via the official YouTube Data API v3 (API-key auth)."""

    name = "ytdata"

    def __init__(self) -> None:
        super().__init__(rps=5.0, base_url=_API_BASE, user_agent=_USER_AGENT)

    def _key(self) -> str:
        key = get_settings().ytdata_api_key
        if not key:
            raise ProviderError("ytdata: YTDATA_API_KEY is not set", degraded=True)
        return key

    async def search(
        self, query: str, *, filter: str = "all", limit: int = 20
    ) -> list[SearchItem]:
        # The Data API has no album/playlist-as-album concept we can map cleanly.
        if filter in {"albums", "playlists"}:
            return []
        key = self._key()
        yt_type = _TYPE_MAP.get(filter, "video")
        data = await self.get_json(
            "/search",
            params={
                "key": key,
                "part": "snippet",
                "type": yt_type,
                "q": query,
                "maxResults": min(max(limit, 1), 50),
                "safeSearch": "none",
            },
            label=f"search:{filter}",
            units=100,
        )
        raw_items: list[dict[str, Any]] = (data or {}).get("items", [])
        if yt_type == "channel":
            return [self._to_artist(r) for r in raw_items if _channel_id(r)]

        video_ids = [vid for r in raw_items if (vid := _video_id(r))]
        durations = await self._durations(key, video_ids) if video_ids else {}
        out: list[SearchItem] = []
        for r in raw_items:
            vid = _video_id(r)
            if vid is None:
                continue
            sn = r.get("snippet") or {}
            out.append(
                SearchItem(
                    type="song",
                    title=_clean_title(str(sn.get("title", ""))),
                    artists=[{"name": sn.get("channelTitle"), "id": sn.get("channelId")}],
                    album=None,
                    video_id=vid,
                    thumbnail=_best_thumbnail(sn.get("thumbnails")),
                    duration_ms=durations.get(vid),
                )
            )
        return out

    async def _durations(self, key: str, ids: list[str]) -> dict[str, int | None]:
        data = await self.get_json(
            "/videos",
            params={"key": key, "part": "contentDetails", "id": ",".join(ids[:50])},
            label="videos:contentDetails",
            units=1,
        )
        out: dict[str, int | None] = {}
        for it in (data or {}).get("items", []):
            vid = it.get("id")
            if isinstance(vid, str):
                out[vid] = _iso8601_to_ms((it.get("contentDetails") or {}).get("duration"))
        return out

    def _to_artist(self, raw: dict[str, Any]) -> SearchItem:
        sn = raw.get("snippet") or {}
        return SearchItem(
            type="artist",
            title=str(sn.get("title", "")),
            browse_id=_channel_id(raw),
            thumbnail=_best_thumbnail(sn.get("thumbnails")),
        )

    async def suggestions(self, query: str) -> list[str]:
        if not query.strip():
            return []
        try:
            async with httpx.AsyncClient(timeout=4.0) as client:
                resp = await client.get(
                    _SUGGEST_URL,
                    params={"client": "firefox", "ds": "yt", "q": query},
                    headers={"User-Agent": _USER_AGENT},
                )
            if resp.status_code != 200:
                return []
            data = resp.json()
        except (httpx.HTTPError, ValueError):
            return []
        if isinstance(data, list) and len(data) > 1 and isinstance(data[1], list):
            return [str(s) for s in data[1]][:10]
        return []


def get_ytdata() -> YtDataProvider:
    return YtDataProvider()
