"""MusicBrainz adapter: recording search + lookup for canonical metadata.

MusicBrainz is the permanent (non-YouTube) source of names, MBIDs and
release links. Hard limit: 1 request/second (enforced by the token bucket).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.config import Settings, get_settings
from app.providers.httpbase import JsonHttpProvider


@dataclass
class MbCandidate:
    recording_mbid: str
    title: str
    artist_credit: str
    artist_mbids: list[str] = field(default_factory=list)
    length_ms: int | None = None
    release_group_mbid: str | None = None
    release_mbid: str | None = None
    mb_score: int = 0  # MusicBrainz's own 0..100 relevance


def _lucene_escape(value: str) -> str:
    out = []
    for ch in value:
        if ch in '+-&|!(){}[]^"~*?:\\/':
            out.append("\\" + ch)
        else:
            out.append(ch)
    return "".join(out)


def _parse_recording(rec: dict[str, Any]) -> MbCandidate:
    credits = rec.get("artist-credit") or []
    names: list[str] = []
    mbids: list[str] = []
    for c in credits:
        if isinstance(c, dict) and "artist" in c:
            artist = c["artist"]
            names.append(str(artist.get("name", "")))
            if artist.get("id"):
                mbids.append(str(artist["id"]))
            join = c.get("joinphrase") or ""
            if join:
                names.append(join)
    artist_credit = "".join(names).strip() or " ".join(
        str(c.get("name", "")) for c in credits if isinstance(c, dict)
    )

    rg_mbid: str | None = None
    rel_mbid: str | None = None
    releases = rec.get("releases") or []
    if releases:
        first = releases[0]
        rel_mbid = first.get("id")
        rg = first.get("release-group") or {}
        rg_mbid = rg.get("id")

    length = rec.get("length")
    return MbCandidate(
        recording_mbid=str(rec["id"]),
        title=str(rec.get("title", "")),
        artist_credit=artist_credit,
        artist_mbids=mbids,
        length_ms=int(length) if isinstance(length, int) else None,
        release_group_mbid=rg_mbid,
        release_mbid=rel_mbid,
        mb_score=int(rec.get("score", 0)),
    )


class MusicBrainzProvider(JsonHttpProvider):
    name = "musicbrainz"

    def __init__(self, settings: Settings | None = None) -> None:
        s = settings or get_settings()
        super().__init__(
            rps=s.rate_musicbrainz_rps,
            base_url=s.musicbrainz_base,
            user_agent=s.musicbrainz_user_agent,
        )

    async def search_recording(
        self, title: str, artist: str, *, limit: int = 8
    ) -> list[MbCandidate]:
        query = f'recording:"{_lucene_escape(title)}"'
        if artist:
            query += f' AND artist:"{_lucene_escape(artist)}"'
        data = await self.get_json(
            "/recording",
            params={"query": query, "fmt": "json", "limit": limit},
            label="recording.search",
        )
        if not data:
            return []
        recordings = data.get("recordings") or []
        return [_parse_recording(r) for r in recordings if r.get("id")]


_instance: MusicBrainzProvider | None = None


def get_musicbrainz() -> MusicBrainzProvider:
    global _instance
    if _instance is None:
        _instance = MusicBrainzProvider()
    return _instance
