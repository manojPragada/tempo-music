"""30-day retention for YouTube-sourced text (🔒 §6.3).

Hard rule: no text with ``text_source == 'youtube'`` may survive 30 days.
Daily the job first tries to *refresh* rows nearing the limit (re-matching them
to MusicBrainz so a permanent name survives); whatever is still YouTube-sourced
past 30 days is *stripped* to NULL, and the ephemeral ``yt_text_cache`` is
purged. Permanent text (musicbrainz/listenbrainz/user) is never touched.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import cast

from sqlalchemy import delete, func, select, update
from sqlalchemy.engine import CursorResult
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import ColumnElement

from app.db.models import Album, Artist, SearchDoc, Track, YtTextCache
from app.util.ids import now_ms

RETENTION_MS = 30 * 24 * 60 * 60 * 1000
REFRESH_MS = 27 * 24 * 60 * 60 * 1000


@dataclass
class RetentionStats:
    cache_purged: int = 0
    tracks_stripped: int = 0
    artists_stripped: int = 0
    albums_stripped: int = 0
    docs_stripped: int = 0


def _effective_age_col(
    model: type[Track] | type[Artist] | type[Album],
) -> ColumnElement[int]:
    # Rows always carry created_at; text_fetched_at is the real signal when set.
    return cast(
        "ColumnElement[int]", func.coalesce(model.text_fetched_at, model.created_at)
    )


def run_retention(now: int | None = None) -> RetentionStats:
    """Strip stale YouTube text and purge the text cache. Network-free."""
    from app.db.engine import session_scope

    now = now or now_ms()
    strip_before = now - RETENTION_MS
    stats = RetentionStats()
    with session_scope() as db:
        _strip_entities(db, strip_before, stats)
        stats.cache_purged = _purge_cache(db, strip_before)
    return stats


def _purge_cache(db: Session, strip_before: int) -> int:
    result = db.execute(
        delete(YtTextCache).where(YtTextCache.fetched_at < strip_before)
    )
    return cast("CursorResult[object]", result).rowcount or 0


def _stale_ids(
    db: Session, model: type[Track] | type[Artist] | type[Album], strip_before: int
) -> list[str]:
    return list(
        db.execute(
            select(model.id).where(
                model.text_source == "youtube",
                _effective_age_col(model) < strip_before,
            )
        ).scalars()
    )


def _strip_entities(db: Session, strip_before: int, stats: RetentionStats) -> None:
    track_ids = _stale_ids(db, Track, strip_before)
    if track_ids:
        db.execute(
            update(Track).where(Track.id.in_(track_ids)).values(title=None, updated_at=now_ms())
        )
        stats.tracks_stripped = len(track_ids)

    artist_ids = _stale_ids(db, Artist, strip_before)
    if artist_ids:
        db.execute(
            update(Artist)
            .where(Artist.id.in_(artist_ids))
            .values(name=None, sort_name=None, updated_at=now_ms())
        )
        stats.artists_stripped = len(artist_ids)

    album_ids = _stale_ids(db, Album, strip_before)
    if album_ids:
        db.execute(
            update(Album).where(Album.id.in_(album_ids)).values(title=None, updated_at=now_ms())
        )
        stats.albums_stripped = len(album_ids)

    # Null the denormalized YouTube-derived fields in the search index too.
    # Permanent fields (tags) are kept.
    stripped = set(track_ids) | set(artist_ids) | set(album_ids)
    if stripped:
        result = db.execute(
            update(SearchDoc)
            .where(SearchDoc.entity_id.in_(stripped))
            .values(title=None, artists=None, album=None, aliases=None, updated_at=now_ms())
        )
        stats.docs_stripped = cast("CursorResult[object]", result).rowcount or 0


async def refresh_due_tracks(now: int | None = None, *, limit: int = 200) -> int:
    """Best-effort: re-enrich YouTube tracks aged 27–30 days so a permanent
    name survives the strip. Failures are swallowed (the strip is the backstop).
    """
    from app.db.engine import session_scope
    from app.providers.base import ProviderError
    from app.services.enrichment import enrich_track

    now = now or now_ms()
    refresh_before = now - REFRESH_MS
    strip_before = now - RETENTION_MS
    with session_scope() as db:
        due = list(
            db.execute(
                select(Track.id).where(
                    Track.text_source == "youtube",
                    _effective_age_col(Track) < refresh_before,
                    _effective_age_col(Track) >= strip_before,
                ).limit(limit)
            ).scalars()
        )

    refreshed = 0
    for track_id in due:
        try:
            if await enrich_track(track_id):
                refreshed += 1
        except ProviderError:
            continue
    return refreshed
