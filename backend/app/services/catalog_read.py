"""Read helpers that assemble playable track items from the local catalog.

Used by the tracks / artists / albums / home / recs routers so every list of
songs the UI receives has the same shape (id, title, artists, thumbnail,
duration, a playable video id). No network calls here — local data only.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Album,
    Artist,
    SearchDoc,
    Track,
    TrackArtist,
    TrackSource,
    YtTextCache,
)


class TrackItem(BaseModel):
    """Matches the frontend SearchResultItem shape for tracks."""

    type: Literal["track"] = "track"
    id: str
    title: str | None
    artists: list[str]
    thumbnail: str | None
    duration_ms: int | None
    video_id: str | None
    explicit: bool


def artist_names(db: Session, track_id: str) -> list[str]:
    rows = db.execute(
        select(Artist.name)
        .join(TrackArtist, TrackArtist.artist_id == Artist.id)
        .where(TrackArtist.track_id == track_id)
        .order_by(TrackArtist.position)
    ).scalars()
    names = [n for n in rows if n]
    if names:
        return names
    doc = db.execute(
        select(SearchDoc).where(
            SearchDoc.entity_type == "track", SearchDoc.entity_id == track_id
        )
    ).scalar_one_or_none()
    return doc.artists.split(", ") if doc and doc.artists else []


def primary_source(db: Session, track_id: str) -> TrackSource | None:
    return db.execute(
        select(TrackSource)
        .where(TrackSource.track_id == track_id, TrackSource.playable == 1)
        .order_by(TrackSource.is_primary.desc(), TrackSource.id)
    ).scalars().first()


def track_thumbnail(db: Session, track: Track, source: TrackSource | None) -> str | None:
    if track.album_id:
        album = db.get(Album, track.album_id)
        if album and album.artwork_url:
            return album.artwork_url
    if source:
        yt = db.get(YtTextCache, source.video_id)
        if yt:
            return yt.thumbnail_url
    return None


def build_track_item(db: Session, track: Track) -> TrackItem:
    source = primary_source(db, track.id)
    return TrackItem(
        id=track.id,
        title=track.title,
        artists=artist_names(db, track.id),
        thumbnail=track_thumbnail(db, track, source),
        duration_ms=track.duration_ms,
        video_id=source.video_id if source else None,
        explicit=bool(track.explicit),
    )


def build_track_items(db: Session, tracks: list[Track]) -> list[TrackItem]:
    return [build_track_item(db, t) for t in tracks]
