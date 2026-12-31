"""Listening stats aggregated from play_events (§7 stats page)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import Artist, PlayEvent, Track, TrackArtist
from app.services.catalog_read import TrackItem, build_track_item
from app.util.ids import now_ms

_DAY_MS = 86_400_000


class TopTrack(BaseModel):
    track: TrackItem
    plays: int
    ms: int


class TopArtist(BaseModel):
    id: str
    name: str | None
    ms: int


class DayPoint(BaseModel):
    date: str  # YYYY-MM-DD (UTC)
    ms: int


class Stats(BaseModel):
    total_plays: int
    total_ms: int
    distinct_tracks: int
    top_tracks: list[TopTrack]
    top_artists: list[TopArtist]
    by_day: list[DayPoint]


def build_stats(db: Session, user_id: str, days: int = 30) -> Stats:
    base = select(PlayEvent).where(
        PlayEvent.user_id == user_id, PlayEvent.played_ms > 0
    )

    total_plays = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    total_ms = (
        db.scalar(
            select(func.coalesce(func.sum(PlayEvent.played_ms), 0)).where(
                PlayEvent.user_id == user_id, PlayEvent.played_ms > 0
            )
        )
        or 0
    )

    track_rows = db.execute(
        select(
            PlayEvent.track_id,
            func.count().label("plays"),
            func.sum(PlayEvent.played_ms).label("ms"),
        )
        .where(PlayEvent.user_id == user_id, PlayEvent.played_ms > 0)
        .group_by(PlayEvent.track_id)
        .order_by(func.sum(PlayEvent.played_ms).desc())
        .limit(10)
    ).all()
    top_tracks: list[TopTrack] = []
    for track_id, plays, ms in track_rows:
        track = db.get(Track, track_id)
        if track is not None:
            top_tracks.append(
                TopTrack(track=build_track_item(db, track), plays=plays, ms=int(ms or 0))
            )

    artist_rows = db.execute(
        select(TrackArtist.artist_id, func.sum(PlayEvent.played_ms).label("ms"))
        .join(PlayEvent, PlayEvent.track_id == TrackArtist.track_id)
        .where(
            PlayEvent.user_id == user_id,
            PlayEvent.played_ms > 0,
            TrackArtist.position == 0,
        )
        .group_by(TrackArtist.artist_id)
        .order_by(func.sum(PlayEvent.played_ms).desc())
        .limit(8)
    ).all()
    top_artists = [
        TopArtist(
            id=artist_id,
            name=(a.name if (a := db.get(Artist, artist_id)) else None),
            ms=int(ms or 0),
        )
        for artist_id, ms in artist_rows
    ]

    distinct_tracks = (
        db.scalar(
            select(func.count(func.distinct(PlayEvent.track_id))).where(
                PlayEvent.user_id == user_id, PlayEvent.played_ms > 0
            )
        )
        or 0
    )

    # Daily totals for the last `days` days (UTC).
    since = now_ms() - days * _DAY_MS
    day_rows = db.execute(
        select(PlayEvent.started_at, PlayEvent.played_ms).where(
            PlayEvent.user_id == user_id,
            PlayEvent.played_ms > 0,
            PlayEvent.started_at >= since,
        )
    ).all()
    buckets: dict[str, int] = {}
    for started_at, ms in day_rows:
        day = datetime.fromtimestamp(started_at / 1000, tz=UTC).strftime("%Y-%m-%d")
        buckets[day] = buckets.get(day, 0) + int(ms or 0)
    by_day = [DayPoint(date=d, ms=buckets[d]) for d in sorted(buckets)]

    return Stats(
        total_plays=total_plays,
        total_ms=int(total_ms),
        distinct_tracks=distinct_tracks,
        top_tracks=top_tracks,
        top_artists=top_artists,
        by_day=by_day,
    )
