"""Playlist CRUD + items with fractional-index ordering (§9)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select

from app.auth.deps import CsrfDep, CurrentUser, DbDep, _error
from app.db.models import Playlist, PlaylistItem
from app.services import library
from app.services import search as search_svc

router = APIRouter(prefix="/playlists", tags=["playlists"])


class PlaylistSummary(BaseModel):
    id: str
    name: str
    description: str | None
    kind: str
    pinned: bool
    track_count: int
    updated_at: int


class PlaylistItemOut(BaseModel):
    item_id: str
    position: str
    track: dict[str, Any]


class PlaylistDetail(PlaylistSummary):
    items: list[PlaylistItemOut]


def _track_dto(db: DbDep, track_id: str) -> dict[str, Any]:
    dto = search_svc.hydrate(db, [{"type": "track", "id": track_id}])
    if dto:
        return dto[0]
    stub: dict[str, Any] = {"type": "track", "id": track_id, "title": None}
    return stub


def _summary(db: DbDep, pl: Playlist) -> PlaylistSummary:
    count = db.execute(
        select(func.count()).where(PlaylistItem.playlist_id == pl.id)
    ).scalar_one()
    return PlaylistSummary(
        id=pl.id, name=pl.name, description=pl.description, kind=pl.kind,
        pinned=bool(pl.pinned), track_count=int(count), updated_at=pl.updated_at,
    )


@router.get("", response_model=list[PlaylistSummary])
def list_playlists(user: CurrentUser, db: DbDep) -> list[PlaylistSummary]:
    rows = db.execute(
        select(Playlist)
        .where(Playlist.user_id == user.id)
        .order_by(Playlist.pinned.desc(), Playlist.updated_at.desc())
    ).scalars()
    return [_summary(db, pl) for pl in rows]


class CreatePlaylist(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)


@router.post("", response_model=PlaylistSummary, dependencies=[CsrfDep])
def create(body: CreatePlaylist, user: CurrentUser, db: DbDep) -> PlaylistSummary:
    pl = library.create_playlist(db, user.id, body.name, body.description)
    return _summary(db, pl)


def _owned(db: DbDep, user: CurrentUser, playlist_id: str) -> Playlist:
    try:
        return library.get_owned(db, user.id, playlist_id)
    except library.LibraryError as exc:
        raise _error("not_found", "Playlist not found.", status.HTTP_404_NOT_FOUND) from exc


@router.get("/{playlist_id}", response_model=PlaylistDetail)
def detail(playlist_id: str, user: CurrentUser, db: DbDep) -> PlaylistDetail:
    pl = _owned(db, user, playlist_id)
    items = db.execute(
        select(PlaylistItem)
        .where(PlaylistItem.playlist_id == pl.id)
        .order_by(PlaylistItem.position)
    ).scalars()
    liked = library.liked_track_ids(db, user.id)
    out: list[PlaylistItemOut] = []
    for it in items:
        track = _track_dto(db, it.track_id)
        track["liked"] = it.track_id in liked
        out.append(PlaylistItemOut(item_id=it.id, position=it.position, track=track))
    base = _summary(db, pl)
    return PlaylistDetail(**base.model_dump(), items=out)


class UpdatePlaylist(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=1000)
    pinned: bool | None = None


@router.patch("/{playlist_id}", response_model=PlaylistSummary, dependencies=[CsrfDep])
def update(
    playlist_id: str, body: UpdatePlaylist, user: CurrentUser, db: DbDep
) -> PlaylistSummary:
    pl = _owned(db, user, playlist_id)
    if body.name is not None:
        pl.name = body.name.strip()
    if body.description is not None:
        pl.description = body.description
    if body.pinned is not None:
        pl.pinned = 1 if body.pinned else 0
    return _summary(db, pl)


@router.delete("/{playlist_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[CsrfDep])
def remove(playlist_id: str, user: CurrentUser, db: DbDep) -> None:
    pl = _owned(db, user, playlist_id)
    db.delete(pl)


class AddItems(BaseModel):
    track_ids: list[str] = Field(min_length=1, max_length=500)


@router.post("/{playlist_id}/items", response_model=list[PlaylistItemOut], dependencies=[CsrfDep])
def add_items(
    playlist_id: str, body: AddItems, user: CurrentUser, db: DbDep
) -> list[PlaylistItemOut]:
    pl = _owned(db, user, playlist_id)
    created = library.add_items(db, pl, body.track_ids)
    liked = library.liked_track_ids(db, user.id)
    out: list[PlaylistItemOut] = []
    for it in created:
        track = _track_dto(db, it.track_id)
        track["liked"] = it.track_id in liked
        out.append(PlaylistItemOut(item_id=it.id, position=it.position, track=track))
    return out


class MoveItem(BaseModel):
    after_id: str | None = None  # place after this item; null = move to front


@router.patch(
    "/{playlist_id}/items/{item_id}",
    response_model=PlaylistItemOut,
    dependencies=[CsrfDep],
)
def move_item(
    playlist_id: str, item_id: str, body: MoveItem, user: CurrentUser, db: DbDep
) -> PlaylistItemOut:
    pl = _owned(db, user, playlist_id)
    try:
        it = library.move_item(db, pl, item_id, body.after_id)
    except library.LibraryError as exc:
        raise _error("bad_request", str(exc), status.HTTP_400_BAD_REQUEST) from exc
    track = _track_dto(db, it.track_id)
    return PlaylistItemOut(item_id=it.id, position=it.position, track=track)


@router.delete(
    "/{playlist_id}/items/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[CsrfDep],
)
def delete_item(playlist_id: str, item_id: str, user: CurrentUser, db: DbDep) -> None:
    pl = _owned(db, user, playlist_id)
    library.remove_item(db, pl, item_id)
