"""Track detail + playback-source resolution (§9, §10.4)."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, status
from pydantic import BaseModel
from sqlalchemy import select

from app.auth.deps import CsrfDep, CurrentUser, DbDep, _error
from app.config import get_settings
from app.db.models import (
    Album,
    Artist,
    Follow,
    Rating,
    SearchDoc,
    Track,
    TrackArtist,
    TrackSource,
    YtTextCache,
)
from app.util.ids import now_ms

router = APIRouter(prefix="/tracks", tags=["tracks"])

# Refresh-on-view: re-enrich a track whose metadata is older than this (§Phase 5).
_STALE_MS = 14 * 24 * 60 * 60 * 1000


class SourceOut(BaseModel):
    video_id: str
    kind: str
    is_primary: bool
    playable: bool


class TrackOut(BaseModel):
    id: str
    title: str | None
    artists: list[str]
    artist_ids: list[str]
    album: str | None
    album_id: str | None
    duration_ms: int | None
    explicit: bool
    thumbnail: str | None
    sources: list[SourceOut]
    liked: bool
    following: bool  # following the primary artist
    has_lyrics: bool


def _artist_names(db: DbDep, track_id: str) -> list[str]:
    rows = db.execute(
        select(Artist.name)
        .join(TrackArtist, TrackArtist.artist_id == Artist.id)
        .where(TrackArtist.track_id == track_id)
        .order_by(TrackArtist.position)
    ).scalars()
    return [n for n in rows if n]


def _sources(db: DbDep, track_id: str) -> list[TrackSource]:
    return list(
        db.execute(
            select(TrackSource)
            .where(TrackSource.track_id == track_id)
            .order_by(TrackSource.is_primary.desc(), TrackSource.id)
        ).scalars()
    )


@router.get("/{track_id}", response_model=TrackOut)
def get_track(
    track_id: str, user: CurrentUser, db: DbDep, background: BackgroundTasks
) -> TrackOut:
    track = db.get(Track, track_id)
    if track is None:
        raise _error("not_found", "Track not found.", status.HTTP_404_NOT_FOUND)

    rating = db.get(Rating, (user.id, track_id))
    liked = rating is not None and rating.value == 1

    sources = _sources(db, track_id)

    album_title = None
    album_art = None
    if track.album_id:
        album = db.get(Album, track.album_id)
        if album:
            album_title = album.title
            album_art = album.artwork_url

    # Prefer permanent (enriched) artwork; fall back to the YouTube thumbnail.
    thumb = album_art
    if thumb is None and sources:
        yt = db.get(YtTextCache, sources[0].video_id)
        thumb = yt.thumbnail_url if yt else None

    # Stale-while-revalidate: refresh enrichment in the background on view.
    stale = track.enriched_at is None or track.enriched_at < now_ms() - _STALE_MS
    if stale and get_settings().enable_scheduler:
        from app.services.enrichment import enrich_track

        background.add_task(enrich_track, track_id)

    artists = _artist_names(db, track_id)
    if not artists:
        doc = db.execute(
            select(SearchDoc).where(
                SearchDoc.entity_type == "track", SearchDoc.entity_id == track_id
            )
        ).scalar_one_or_none()
        if doc and doc.artists:
            artists = doc.artists.split(", ")

    artist_ids = list(
        db.execute(
            select(TrackArtist.artist_id)
            .where(TrackArtist.track_id == track_id)
            .order_by(TrackArtist.position)
        ).scalars()
    )
    following = bool(
        artist_ids and db.get(Follow, (user.id, artist_ids[0])) is not None
    )

    return TrackOut(
        id=track.id,
        title=track.title,
        artists=artists,
        artist_ids=artist_ids,
        album=album_title,
        album_id=track.album_id,
        duration_ms=track.duration_ms,
        explicit=bool(track.explicit),
        thumbnail=thumb,
        sources=[
            SourceOut(
                video_id=s.video_id,
                kind=s.kind,
                is_primary=bool(s.is_primary),
                playable=bool(s.playable),
            )
            for s in sources
        ],
        liked=liked,
        following=following,
        has_lyrics=False,  # Phase 7
    )


class SourceFailed(BaseModel):
    video_id: str
    code: int


class NextSource(BaseModel):
    video_id: str | None
    kind: str | None


# Error codes that mean this video can never be embedded here (§10.4).
_UNPLAYABLE_CODES = {100, 101, 150}


@router.post("/{track_id}/source-failed", response_model=NextSource, dependencies=[CsrfDep])
def source_failed(
    track_id: str, body: SourceFailed, _user: CurrentUser, db: DbDep
) -> NextSource:
    source = db.execute(
        select(TrackSource).where(
            TrackSource.track_id == track_id, TrackSource.video_id == body.video_id
        )
    ).scalar_one_or_none()
    if source is not None:
        source.fail_count += 1
        source.last_error = body.code
        source.last_verified_at = now_ms()
        if body.code in _UNPLAYABLE_CODES or source.fail_count >= 3:
            source.playable = 0
            source.is_primary = 0

    nxt = db.execute(
        select(TrackSource)
        .where(
            TrackSource.track_id == track_id,
            TrackSource.playable == 1,
            TrackSource.video_id != body.video_id,
        )
        .order_by(TrackSource.is_primary.desc(), TrackSource.id)
    ).scalars().first()
    if nxt is None:
        return NextSource(video_id=None, kind=None)
    nxt.is_primary = 1
    return NextSource(video_id=nxt.video_id, kind=nxt.kind)


class ResolveRequest(BaseModel):
    video_ids: list[str]


class ResolvedItem(BaseModel):
    video_id: str
    track_id: str


@router.post("/resolve", response_model=list[ResolvedItem], dependencies=[CsrfDep])
def resolve(body: ResolveRequest, _user: CurrentUser, db: DbDep) -> list[ResolvedItem]:
    if not body.video_ids:
        return []
    rows = db.execute(
        select(TrackSource.video_id, TrackSource.track_id).where(
            TrackSource.video_id.in_(body.video_ids)
        )
    ).all()
    return [ResolvedItem(video_id=v, track_id=t) for v, t in rows]
