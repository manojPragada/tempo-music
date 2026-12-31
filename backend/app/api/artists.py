"""Artist detail: header, tags, top tracks, follow state (§9)."""

from __future__ import annotations

from fastapi import APIRouter, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.auth.deps import CurrentUser, DbDep, _error
from app.db.models import (
    Artist,
    EntityTag,
    Follow,
    Track,
    TrackArtist,
)
from app.services.catalog_read import TrackItem, build_track_items

router = APIRouter(prefix="/artists", tags=["artists"])


class ArtistOut(BaseModel):
    id: str
    name: str | None
    image: str | None
    following: bool
    tags: list[str]
    tracks: list[TrackItem]


@router.get("/{artist_id}", response_model=ArtistOut)
def get_artist(artist_id: str, user: CurrentUser, db: DbDep) -> ArtistOut:
    artist = db.get(Artist, artist_id)
    if artist is None:
        raise _error("not_found", "Artist not found.", status.HTTP_404_NOT_FOUND)

    following = db.get(Follow, (user.id, artist_id)) is not None

    tags = list(
        db.execute(
            select(EntityTag.tag)
            .where(EntityTag.entity_type == "artist", EntityTag.entity_id == artist_id)
            .order_by(EntityTag.count.desc())
            .limit(8)
        ).scalars()
    )

    tracks = list(
        db.execute(
            select(Track)
            .join(TrackArtist, TrackArtist.track_id == Track.id)
            .where(TrackArtist.artist_id == artist_id)
            .order_by(Track.popularity.desc(), func.coalesce(Track.title, ""))
            .limit(50)
        ).scalars()
    )

    return ArtistOut(
        id=artist.id,
        name=artist.name,
        image=artist.image_url,
        following=following,
        tags=tags,
        tracks=build_track_items(db, tracks),
    )
