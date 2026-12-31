"""ListenBrainz adapter: permanent tags (via /metadata) and similar artists
(via /lb-radio). Free; a token only relaxes rate limits. MBID-keyed endpoints
need no auth. Replaces Last.fm (which became Pro-only in 2025-12)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.config import Settings, get_settings
from app.providers.httpbase import JsonHttpProvider


@dataclass
class TagHit:
    tag: str
    count: int
    genre_mbid: str | None = None


@dataclass
class SimilarArtist:
    artist_mbid: str
    name: str | None
    score: float


def _parse_tags(entry: Any) -> list[TagHit]:
    """Pull recording-level tags out of one metadata response entry."""
    if not isinstance(entry, dict):
        return []
    tag_block = entry.get("tag") or {}
    recording_tags = tag_block.get("recording") or []
    hits: list[TagHit] = []
    for t in recording_tags:
        if isinstance(t, dict) and t.get("tag"):
            hits.append(
                TagHit(
                    tag=str(t["tag"]),
                    count=int(t.get("count", 1)),
                    genre_mbid=t.get("genre_mbid"),
                )
            )
    return hits


class ListenBrainzProvider(JsonHttpProvider):
    name = "listenbrainz"

    def __init__(self, settings: Settings | None = None) -> None:
        s = settings or get_settings()
        headers = (
            {"Authorization": f"Token {s.listenbrainz_token}"}
            if s.listenbrainz_token
            else None
        )
        super().__init__(
            rps=s.rate_listenbrainz_rps,
            base_url=s.listenbrainz_base,
            user_agent=s.musicbrainz_user_agent,
            headers=headers,
        )

    async def recording_tags(
        self, recording_mbids: list[str]
    ) -> dict[str, list[TagHit]]:
        if not recording_mbids:
            return {}
        data = await self.get_json(
            "/1/metadata/recording/",
            params={"recording_mbids": ",".join(recording_mbids), "inc": "tag"},
            label="metadata.recording",
        )
        if not isinstance(data, dict):
            return {}
        return {mbid: _parse_tags(entry) for mbid, entry in data.items()}

    async def similar_artists(
        self, artist_mbid: str, *, mode: str = "medium", max_similar: int = 20
    ) -> list[SimilarArtist]:
        # lb-radio requires pop_begin/pop_end and max_recordings_per_artist >= 1
        # (verified live 2026-12-31; omitting the pop bounds returns 400).
        data = await self.get_json(
            f"/1/lb-radio/artist/{artist_mbid}",
            params={
                "mode": mode,
                "max_similar_artists": max_similar,
                "max_recordings_per_artist": 1,
                "pop_begin": 0,
                "pop_end": 100,
            },
            label="lb-radio.artist",
        )
        # The endpoint's exact shape is under-documented; accept the seed-keyed
        # dict form and the flat list form, and de-dupe by artist mbid.
        rows: list[dict[str, Any]] = []
        if isinstance(data, dict):
            for value in data.values():
                if isinstance(value, list):
                    rows.extend(r for r in value if isinstance(r, dict))
        elif isinstance(data, list):
            rows = [r for r in data if isinstance(r, dict)]

        seen: set[str] = set()
        out: list[SimilarArtist] = []
        for r in rows:
            mbid = r.get("similar_artist_mbid") or r.get("artist_mbid")
            if not mbid or mbid == artist_mbid or mbid in seen:
                continue
            seen.add(str(mbid))
            out.append(
                SimilarArtist(
                    artist_mbid=str(mbid),
                    name=r.get("similar_artist_name") or r.get("name"),
                    score=float(r.get("score", r.get("total_listen_count", 0)) or 0),
                )
            )
        return out


_instance: ListenBrainzProvider | None = None


def get_listenbrainz() -> ListenBrainzProvider:
    global _instance
    if _instance is None:
        _instance = ListenBrainzProvider()
    return _instance
