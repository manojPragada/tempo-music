"""Album detail: header, artwork, ordered tracks (§9)."""

from __future__ import annotations

from fastapi import APIRouter, status
from pydantic import BaseModel
from sqlalchemy import func, select

from app.auth.deps import CurrentUser, DbDep, _error
from app.db.models import Album, AlbumArtist, Artist, Track
from app.services.catalog_read import TrackItem, build_track_items

router = APIRouter(prefix="/albums", tags=["albums"])


class AlbumOut(BaseModel):
    id: str
    title: str | None
    artists: list[str]
    year: int | None
    artwork: str | None
    tracks: list[TrackItem]


@router.get("/{album_id}", response_model=AlbumOut)
def get_album(album_id: str, _user: CurrentUser, db: DbDep) -> AlbumOut:
    album = db.get(Album, album_id)
    if album is None:
        raise _error("not_found", "Album not found.", status.HTTP_404_NOT_FOUND)

    artists = list(
        db.execute(
            select(Artist.name)
            .join(AlbumArtist, AlbumArtist.artist_id == Artist.id)
            .where(AlbumArtist.album_id == album_id)
            .order_by(AlbumArtist.position)
        ).scalars()
    )

    tracks = list(
        db.execute(
            select(Track)
            .where(Track.album_id == album_id)
            .order_by(func.coalesce(Track.track_no, 9999), func.coalesce(Track.title, ""))
        ).scalars()
    )

    return AlbumOut(
        id=album.id,
        title=album.title,
        artists=[a for a in artists if a],
        year=album.year,
        artwork=album.artwork_url,
        tracks=build_track_items(db, tracks),
    )
