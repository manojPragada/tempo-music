"""Library aggregation + ratings + follows (§9)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, status
from pydantic import BaseModel, Field
from sqlalchemy import select

from app.auth.deps import CsrfDep, CurrentUser, DbDep
from app.db.models import Artist, Follow, PlayEvent, Rating
from app.services import library
from app.services import search as search_svc

router = APIRouter(tags=["library"])


class ArtistBrief(BaseModel):
    id: str
    name: str | None
    thumbnail: str | None


class LibraryOut(BaseModel):
    liked: list[dict[str, Any]]
    artists: list[ArtistBrief]
    recent: list[dict[str, Any]]


@router.get("/library", response_model=LibraryOut)
def get_library(user: CurrentUser, db: DbDep) -> LibraryOut:
    liked_ids = list(
        db.execute(
            select(Rating.track_id)
            .where(Rating.user_id == user.id, Rating.value == 1)
            .order_by(Rating.at.desc())
            .limit(200)
        ).scalars()
    )
    liked = search_svc.hydrate(db, [{"type": "track", "id": t} for t in liked_ids])
    for dto in liked:
        dto["liked"] = True

    artists = [
        ArtistBrief(id=a.id, name=a.name, thumbnail=a.image_url)
        for a in db.execute(
            select(Artist)
            .join(Follow, Follow.artist_id == Artist.id)
            .where(Follow.user_id == user.id)
            .order_by(Follow.at.desc())
        ).scalars()
    ]

    recent_ids: list[str] = []
    seen: set[str] = set()
    for tid in db.execute(
        select(PlayEvent.track_id)
        .where(PlayEvent.user_id == user.id)
        .order_by(PlayEvent.started_at.desc())
        .limit(100)
    ).scalars():
        if tid not in seen:
            seen.add(tid)
            recent_ids.append(tid)
        if len(recent_ids) >= 20:
            break
    recent = search_svc.hydrate(db, [{"type": "track", "id": t} for t in recent_ids])

    return LibraryOut(liked=liked, artists=artists, recent=recent)


class RatingBody(BaseModel):
    value: int = Field(ge=-1, le=1)


@router.put(
    "/ratings/{track_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[CsrfDep],
)
def put_rating(track_id: str, body: RatingBody, user: CurrentUser, db: DbDep) -> None:
    if body.value == 0:
        library.clear_rating(db, user.id, track_id)
    else:
        library.set_rating(db, user.id, track_id, body.value)


@router.delete(
    "/ratings/{track_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[CsrfDep],
)
def delete_rating(track_id: str, user: CurrentUser, db: DbDep) -> None:
    library.clear_rating(db, user.id, track_id)


@router.put(
    "/follows/{artist_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[CsrfDep],
)
def put_follow(artist_id: str, user: CurrentUser, db: DbDep) -> None:
    library.follow(db, user.id, artist_id)


@router.delete(
    "/follows/{artist_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[CsrfDep],
)
def delete_follow(artist_id: str, user: CurrentUser, db: DbDep) -> None:
    library.unfollow(db, user.id, artist_id)
