"""Local-first search (§7): normalize → cache → FTS re-rank → provider fallback.

The provider is only consulted when local results are empty or the caller forces
a remote search ("Search YouTube Music"). Every query and its result IDs are
cached so repeat searches never hit the provider.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any

from rapidfuzz import fuzz
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.models import (
    Album,
    Artist,
    SearchDoc,
    SearchHistory,
    SearchQuery,
    Track,
    TrackSource,
    YtTextCache,
)
from app.providers.base import ProviderError
from app.providers.ytmusic import YtMusicProvider
from app.services import catalog
from app.util.ids import now_ms

JsonDict = dict[str, Any]

_FILLER = {"official", "video", "lyrics", "audio", "hd", "4k", "mv", "m/v"}
_CACHE_TTL_MS = 7 * 86_400_000
_LOCAL_SCORE_FLOOR = 0.42
_WORD_RE = re.compile(r"[^\w&']+", re.UNICODE)


@dataclass
class SearchResult:
    source: str  # cache|local|remote
    degraded: bool
    results: list[JsonDict] = field(default_factory=list)
    has_more_remote: bool = False


def normalize(q: str) -> str:
    q = unicodedata.normalize("NFKC", q).lower().strip()
    q = _WORD_RE.sub(" ", q)
    tokens = [t for t in q.split() if t and t not in _FILLER]
    return " ".join(tokens)


def _tokens(norm: str) -> list[str]:
    return [t for t in norm.split() if t]


# --------------------------------------------------------------------------- #
# Local FTS
# --------------------------------------------------------------------------- #


def _fts_doc_ids(db: Session, norm: str, limit: int) -> set[int]:
    tokens = _tokens(norm)
    if not tokens:
        return set()
    ids: set[int] = set()

    # Prefix search: every token must match (precise, fast).
    prefix_query = " ".join(f"{_escape(t)}*" for t in tokens)
    rows = db.execute(
        text("SELECT rowid FROM fts_words WHERE fts_words MATCH :q LIMIT :lim"),
        {"q": prefix_query, "lim": limit},
    ).all()
    ids.update(r[0] for r in rows)

    # Trigram candidates: per token (substring match), unioned. A correctly
    # spelled token pulls in docs even when another token is mistyped; the
    # rapidfuzz re-rank then decides. (Trigram matches substrings, not
    # transpositions, so searching the whole mistyped string would miss.)
    for tok in tokens:
        if len(tok) >= 3:
            tri_rows = db.execute(
                text("SELECT rowid FROM fts_tri WHERE fts_tri MATCH :q LIMIT :lim"),
                {"q": _escape(tok), "lim": limit},
            ).all()
            ids.update(r[0] for r in tri_rows)
    return ids


def _escape(term: str) -> str:
    # Wrap in double quotes for FTS5 and escape embedded quotes.
    return '"' + term.replace('"', '""') + '"'


def _rerank(docs: list[SearchDoc], raw_q: str, filter: str) -> list[tuple[SearchDoc, float]]:
    scored: list[tuple[SearchDoc, float]] = []
    for d in docs:
        if filter != "all" and d.entity_type != _filter_to_entity(filter):
            continue
        candidates = [
            c
            for c in (d.title, d.artists, f"{d.title or ''} {d.artists or ''}".strip())
            if c
        ]
        # WRatio handles partials/typos better than token_set alone; take the
        # best match across title, artists and the combined string.
        fuzzy = max((fuzz.WRatio(raw_q, c) for c in candidates), default=0.0) / 100.0
        score = 0.7 * fuzzy + 0.3 * min(d.popularity, 1.0)
        if score >= _LOCAL_SCORE_FLOOR:
            scored.append((d, score))
    scored.sort(key=lambda x: x[1], reverse=True)
    return scored


def _filter_to_entity(filter: str) -> str:
    return {"songs": "track", "videos": "track", "albums": "album", "artists": "artist"}.get(
        filter, "track"
    )


def local_search(db: Session, raw_q: str, norm: str, filter: str, limit: int) -> list[JsonDict]:
    doc_ids = _fts_doc_ids(db, norm, limit * 3)
    if not doc_ids:
        return []
    docs = list(db.execute(select(SearchDoc).where(SearchDoc.doc_id.in_(doc_ids))).scalars())
    ranked = _rerank(docs, raw_q, filter)[:limit]
    refs = [{"type": d.entity_type, "id": d.entity_id} for d, _ in ranked]
    return hydrate(db, refs)


# --------------------------------------------------------------------------- #
# Hydration
# --------------------------------------------------------------------------- #


def _track_dto(db: Session, track: Track) -> JsonDict:
    primary = (
        db.execute(
            select(TrackSource)
            .where(TrackSource.track_id == track.id)
            .order_by(TrackSource.is_primary.desc())
        )
        .scalars()
        .first()
    )
    thumb = None
    if primary is not None:
        yt = db.get(YtTextCache, primary.video_id)
        thumb = yt.thumbnail_url if yt else None
    # Artist names come from the denormalized search doc.
    doc = db.execute(
        select(SearchDoc).where(
            SearchDoc.entity_type == "track", SearchDoc.entity_id == track.id
        )
    ).scalar_one_or_none()
    artist_names = doc.artists.split(", ") if doc and doc.artists else []
    return {
        "type": "track",
        "id": track.id,
        "title": track.title,
        "artists": artist_names,
        "duration_ms": track.duration_ms,
        "thumbnail": thumb,
        "video_id": primary.video_id if primary else None,
        "explicit": bool(track.explicit),
    }


def _album_dto(album: Album) -> JsonDict:
    return {
        "type": "album",
        "id": album.id,
        "title": album.title,
        "year": album.year,
        "thumbnail": album.artwork_url,
    }


def _artist_dto(artist: Artist) -> JsonDict:
    return {
        "type": "artist",
        "id": artist.id,
        "title": artist.name,
        "thumbnail": artist.image_url,
    }


def hydrate(db: Session, refs: list[JsonDict]) -> list[JsonDict]:
    out: list[JsonDict] = []
    for ref in refs:
        if ref["type"] == "track":
            track = db.get(Track, ref["id"])
            if track is not None:
                out.append(_track_dto(db, track))
        elif ref["type"] == "album":
            album = db.get(Album, ref["id"])
            if album is not None:
                out.append(_album_dto(album))
        elif ref["type"] == "artist":
            artist = db.get(Artist, ref["id"])
            if artist is not None:
                out.append(_artist_dto(artist))
    return out


# --------------------------------------------------------------------------- #
# Cache
# --------------------------------------------------------------------------- #


def _cache_get(db: Session, norm: str, filter: str) -> SearchQuery | None:
    row = db.execute(
        select(SearchQuery)
        .where(SearchQuery.norm_q == norm, SearchQuery.filter == filter)
        .order_by(SearchQuery.fetched_at.desc())
    ).scalars().first()
    if row is None:
        return None
    if now_ms() - row.fetched_at > _CACHE_TTL_MS:
        return None
    return row


def _cache_put(db: Session, norm: str, filter: str, provider: str, refs: list[JsonDict]) -> None:
    existing = db.execute(
        select(SearchQuery).where(
            SearchQuery.norm_q == norm,
            SearchQuery.filter == filter,
            SearchQuery.provider == provider,
        )
    ).scalar_one_or_none()
    payload = json.dumps(refs)
    now = now_ms()
    if existing is None:
        db.add(
            SearchQuery(
                norm_q=norm,
                filter=filter,
                provider=provider,
                result_ids_json=payload,
                fetched_at=now,
                hit_count=0,
            )
        )
    else:
        existing.result_ids_json = payload
        existing.fetched_at = now


# --------------------------------------------------------------------------- #
# Orchestration
# --------------------------------------------------------------------------- #


async def run_search(
    db: Session,
    provider: YtMusicProvider,
    *,
    raw_q: str,
    filter: str,
    limit: int,
    user_id: str | None,
    force_remote: bool,
) -> SearchResult:
    norm = normalize(raw_q)
    if not norm:
        return SearchResult(source="local", degraded=False, results=[])

    result = await _search(db, provider, raw_q, norm, filter, limit, force_remote)

    # The search history write is deferred to the end: it must not hold a write
    # lock on the request connection while a provider call runs, because provider
    # usage accounting writes from a separate connection (SQLite serializes
    # writers, so a held lock there would block and time out).
    if user_id:
        db.add(SearchHistory(user_id=user_id, raw_q=raw_q, at=now_ms()))
    return result


async def _search(
    db: Session,
    provider: YtMusicProvider,
    raw_q: str,
    norm: str,
    filter: str,
    limit: int,
    force_remote: bool,
) -> SearchResult:
    # 1. Exact cache hit (recent) — zero provider calls.
    if not force_remote:
        cached = _cache_get(db, norm, filter)
        if cached is not None:
            cached.hit_count += 1
            cached.last_hit_at = now_ms()
            refs = json.loads(cached.result_ids_json)
            return SearchResult(
                source="cache", degraded=provider.degraded, results=hydrate(db, refs)
            )

        # 2. Local FTS.
        local = local_search(db, raw_q, norm, filter, limit)
        if local:
            return SearchResult(
                source="local",
                degraded=provider.degraded,
                results=local,
                has_more_remote=True,
            )

    # 3. Remote fallback (or forced).
    try:
        items = await provider.search(raw_q, filter=filter, limit=limit)
    except ProviderError:
        # Degraded: return any local hits rather than failing.
        local = local_search(db, raw_q, norm, filter, limit)
        return SearchResult(source="local", degraded=True, results=local)

    refs = catalog.upsert_items(db, items)
    _cache_put(db, norm, filter, "ytmusic", refs)
    return SearchResult(source="remote", degraded=False, results=hydrate(db, refs))
