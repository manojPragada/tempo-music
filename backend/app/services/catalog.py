"""Upsert YouTube Music results into the catalog (Phase 2).

YouTube-sourced text lands in ``yt_text_cache`` and in catalog rows marked
``text_source='youtube'`` (subject to the 30-day rule in Phase 5). MusicBrainz
matching and dedupe-by-MBID are added in Phase 5; here we dedupe by the YouTube
identifiers (video id, browse id).
"""

from __future__ import annotations

import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    Album,
    AlbumArtist,
    Artist,
    SearchDoc,
    Track,
    TrackArtist,
    TrackSource,
    YtTextCache,
)
from app.providers.ytmusic import SearchItem
from app.util.ids import now_ms

EntityRef = dict[str, str]


def _artist_names(item_artists: list[dict[str, str | None]]) -> str:
    return ", ".join(str(a["name"]) for a in item_artists if a.get("name"))


def _upsert_artist(db: Session, name: str, channel_id: str | None, image: str | None) -> Artist:
    artist: Artist | None = None
    if channel_id:
        artist = db.execute(
            select(Artist).where(Artist.yt_channel_id == channel_id)
        ).scalar_one_or_none()
    if artist is None and name:
        artist = db.execute(
            select(Artist).where(Artist.name == name, Artist.text_source == "youtube")
        ).scalar_one_or_none()
    now = now_ms()
    if artist is None:
        artist = Artist(
            name=name,
            yt_channel_id=channel_id,
            text_source="youtube",
            text_fetched_at=now,
            image_url=image,
            image_source="youtube" if image else None,
            created_at=now,
            updated_at=now,
        )
        db.add(artist)
        db.flush()
    else:
        if channel_id and not artist.yt_channel_id:
            artist.yt_channel_id = channel_id
        if image and not artist.image_url:
            artist.image_url = image
            artist.image_source = "youtube"
        artist.updated_at = now
    return artist


def _upsert_album(db: Session, item: SearchItem) -> Album:
    album: Album | None = None
    if item.browse_id:
        album = db.execute(
            select(Album).where(Album.yt_browse_id == item.browse_id)
        ).scalar_one_or_none()
    now = now_ms()
    if album is None:
        album = Album(
            title=item.title,
            yt_browse_id=item.browse_id,
            year=item.year,
            text_source="youtube",
            text_fetched_at=now,
            artwork_url=item.thumbnail,
            artwork_source="youtube" if item.thumbnail else None,
            created_at=now,
            updated_at=now,
        )
        db.add(album)
        db.flush()
        for pos, a in enumerate(item.artists):
            if a.get("name"):
                artist = _upsert_artist(db, a["name"] or "", a.get("id"), None)
                db.add(AlbumArtist(album_id=album.id, artist_id=artist.id, position=pos))
    else:
        album.updated_at = now
        if item.thumbnail and not album.artwork_url:
            album.artwork_url = item.thumbnail
            album.artwork_source = "youtube"
    return album


def _find_track_by_video(db: Session, video_id: str) -> Track | None:
    src = db.execute(
        select(TrackSource).where(TrackSource.video_id == video_id)
    ).scalar_one_or_none()
    return src.track if src is not None else None


def _upsert_track(db: Session, item: SearchItem) -> Track:
    assert item.video_id is not None
    track = _find_track_by_video(db, item.video_id)
    now = now_ms()
    if track is None:
        track = Track(
            title=item.title,
            duration_ms=item.duration_ms,
            text_source="youtube",
            text_fetched_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(track)
        db.flush()
        for pos, a in enumerate(item.artists):
            if a.get("name"):
                artist = _upsert_artist(db, a["name"] or "", a.get("id"), None)
                db.add(TrackArtist(track_id=track.id, artist_id=artist.id, position=pos))
        kind = "song" if item.type == "song" else "video"
        db.add(
            TrackSource(
                track_id=track.id,
                provider="youtube",
                video_id=item.video_id,
                kind=kind,
                duration_ms=item.duration_ms,
                is_primary=1,
                playable=1,
                last_verified_at=now,
            )
        )
    else:
        track.updated_at = now

    _cache_yt_text(db, item)
    return track


def _cache_yt_text(db: Session, item: SearchItem) -> None:
    if not item.video_id:
        return
    row = db.get(YtTextCache, item.video_id)
    now = now_ms()
    artists_json = json.dumps([a.get("name") for a in item.artists if a.get("name")])
    if row is None:
        db.add(
            YtTextCache(
                video_id=item.video_id,
                title=item.title,
                album_title=item.album["name"] if item.album else None,
                artists_json=artists_json,
                thumbnail_url=item.thumbnail,
                fetched_at=now,
            )
        )
    else:
        row.title = item.title
        row.artists_json = artists_json
        row.thumbnail_url = item.thumbnail
        row.fetched_at = now


def _rebuild_doc(
    db: Session, entity_type: str, entity_id: str, *, title: str, artists: str, album: str | None
) -> None:
    doc = db.execute(
        select(SearchDoc).where(
            SearchDoc.entity_type == entity_type, SearchDoc.entity_id == entity_id
        )
    ).scalar_one_or_none()
    now = now_ms()
    if doc is None:
        db.add(
            SearchDoc(
                entity_type=entity_type,
                entity_id=entity_id,
                title=title,
                artists=artists,
                album=album,
                updated_at=now,
            )
        )
    else:
        doc.title = title
        doc.artists = artists
        doc.album = album
        doc.updated_at = now


def upsert_item(db: Session, item: SearchItem) -> EntityRef | None:
    """Persist one search result; return its internal entity reference."""
    if item.type in {"song", "video"} and item.video_id:
        track = _upsert_track(db, item)
        _rebuild_doc(
            db,
            "track",
            track.id,
            title=item.title,
            artists=_artist_names(item.artists),
            album=item.album["name"] if item.album else None,
        )
        return {"type": "track", "id": track.id}
    if item.type == "album":
        album = _upsert_album(db, item)
        _rebuild_doc(
            db, "album", album.id, title=item.title, artists=_artist_names(item.artists), album=None
        )
        return {"type": "album", "id": album.id}
    if item.type == "artist":
        artist = _upsert_artist(db, item.title, item.browse_id, item.thumbnail)
        _rebuild_doc(db, "artist", artist.id, title=item.title, artists="", album=None)
        return {"type": "artist", "id": artist.id}
    return None  # playlists not yet in the catalog schema


def upsert_items(db: Session, items: list[SearchItem]) -> list[EntityRef]:
    refs: list[EntityRef] = []
    for item in items:
        ref = upsert_item(db, item)
        if ref is not None:
            refs.append(ref)
    return refs
