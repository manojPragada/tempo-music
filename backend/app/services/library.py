"""User-library operations: likes, follows, playlists (Phase 4)."""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db.models import Follow, Playlist, PlaylistItem, Rating
from app.util.fracindex import key_between, keys_after
from app.util.ids import new_id, now_ms


class LibraryError(ValueError):
    pass


# --- ratings ---------------------------------------------------------------- #


def set_rating(db: Session, user_id: str, track_id: str, value: int) -> None:
    if value not in (1, -1):
        raise LibraryError("rating must be 1 or -1")
    row = db.get(Rating, (user_id, track_id))
    if row is None:
        db.add(Rating(user_id=user_id, track_id=track_id, value=value, at=now_ms()))
    else:
        row.value = value
        row.at = now_ms()


def clear_rating(db: Session, user_id: str, track_id: str) -> None:
    db.execute(
        delete(Rating).where(Rating.user_id == user_id, Rating.track_id == track_id)
    )


def liked_track_ids(db: Session, user_id: str) -> set[str]:
    rows = db.execute(
        select(Rating.track_id).where(Rating.user_id == user_id, Rating.value == 1)
    ).scalars()
    return set(rows)


# --- follows ---------------------------------------------------------------- #


def follow(db: Session, user_id: str, artist_id: str) -> None:
    if db.get(Follow, (user_id, artist_id)) is None:
        db.add(Follow(user_id=user_id, artist_id=artist_id, at=now_ms()))


def unfollow(db: Session, user_id: str, artist_id: str) -> None:
    db.execute(
        delete(Follow).where(Follow.user_id == user_id, Follow.artist_id == artist_id)
    )


# --- playlists -------------------------------------------------------------- #


def get_owned(db: Session, user_id: str, playlist_id: str) -> Playlist:
    pl = db.get(Playlist, playlist_id)
    if pl is None or pl.user_id != user_id:
        raise LibraryError("playlist not found")
    return pl


def create_playlist(db: Session, user_id: str, name: str, description: str | None) -> Playlist:
    name = name.strip()
    if not name:
        raise LibraryError("name required")
    now = now_ms()
    pl = Playlist(
        id=new_id(), user_id=user_id, name=name, description=description,
        created_at=now, updated_at=now,
    )
    db.add(pl)
    db.flush()
    return pl


def _ordered_items(db: Session, playlist_id: str) -> list[PlaylistItem]:
    return list(
        db.execute(
            select(PlaylistItem)
            .where(PlaylistItem.playlist_id == playlist_id)
            .order_by(PlaylistItem.position)
        ).scalars()
    )


def add_items(db: Session, pl: Playlist, track_ids: list[str]) -> list[PlaylistItem]:
    items = _ordered_items(db, pl.id)
    last_pos = items[-1].position if items else None
    keys = keys_after(last_pos, len(track_ids))
    created: list[PlaylistItem] = []
    now = now_ms()
    for track_id, key in zip(track_ids, keys, strict=True):
        item = PlaylistItem(
            id=new_id(), playlist_id=pl.id, track_id=track_id, position=key, added_at=now
        )
        db.add(item)
        created.append(item)
    pl.updated_at = now
    db.flush()
    return created


def move_item(db: Session, pl: Playlist, item_id: str, after_id: str | None) -> PlaylistItem:
    """Place ``item_id`` directly after ``after_id`` (None = move to the front)."""
    items = _ordered_items(db, pl.id)
    target = next((i for i in items if i.id == item_id), None)
    if target is None:
        raise LibraryError("item not found")
    remaining = [i for i in items if i.id != item_id]

    if after_id is None:
        lower, upper = None, remaining[0].position if remaining else None
    else:
        idx = next((n for n, i in enumerate(remaining) if i.id == after_id), None)
        if idx is None:
            raise LibraryError("anchor not found")
        lower = remaining[idx].position
        upper = remaining[idx + 1].position if idx + 1 < len(remaining) else None

    target.position = key_between(lower, upper)
    pl.updated_at = now_ms()
    db.flush()
    return target


def remove_item(db: Session, pl: Playlist, item_id: str) -> None:
    db.execute(
        delete(PlaylistItem).where(
            PlaylistItem.id == item_id, PlaylistItem.playlist_id == pl.id
        )
    )
    pl.updated_at = now_ms()
