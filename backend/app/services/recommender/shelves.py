"""Home shelves and Up Next, built from the taste profile and local catalog
(§8.3–8.6). Local candidates only: recency, affinity, followed artists, shared
tags, rediscovery. MMR-style diversity caps songs per artist."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.db.models import Artist, EntityTag, PlayEvent, Track, TrackArtist
from app.services.catalog_read import TrackItem, build_track_items

from .profile import TasteProfile, build_profile


@dataclass
class Shelf:
    key: str
    title: str
    tracks: list[TrackItem]


def _recent_track_ids(db: Session, user_id: str, limit: int) -> list[str]:
    rows = db.execute(
        select(PlayEvent.track_id, func.max(PlayEvent.started_at).label("m"))
        .where(PlayEvent.user_id == user_id)
        .group_by(PlayEvent.track_id)
        .order_by(desc("m"))
        .limit(limit)
    ).all()
    return [r[0] for r in rows]


def _primary_artist(db: Session, track_ids: list[str]) -> dict[str, str]:
    if not track_ids:
        return {}
    rows = db.execute(
        select(TrackArtist.track_id, TrackArtist.artist_id)
        .where(TrackArtist.track_id.in_(track_ids), TrackArtist.position == 0)
    ).all()
    return {t: a for t, a in rows}  # noqa: C416  (rows are Row, not a 2-tuple iterable)


def _diversify(db: Session, track_ids: list[str], limit: int, per_artist: int = 2) -> list[str]:
    """Keep order, drop duplicates, and cap tracks per primary artist."""
    primary = _primary_artist(db, track_ids)
    seen: set[str] = set()
    counts: dict[str, int] = {}
    out: list[str] = []
    for tid in track_ids:
        if tid in seen:
            continue
        artist = primary.get(tid, tid)
        if counts.get(artist, 0) >= per_artist:
            continue
        seen.add(tid)
        counts[artist] = counts.get(artist, 0) + 1
        out.append(tid)
        if len(out) >= limit:
            break
    return out


def _items(db: Session, track_ids: list[str]) -> list[TrackItem]:
    if not track_ids:
        return []
    tracks = {t.id: t for t in db.execute(select(Track).where(Track.id.in_(track_ids))).scalars()}
    ordered = [tracks[i] for i in track_ids if i in tracks]
    # Only tracks that have a playable source make the cut.
    return [it for it in build_track_items(db, ordered) if it.video_id]


def _tracks_by_artists(db: Session, artist_ids: list[str], limit: int) -> list[str]:
    if not artist_ids:
        return []
    rows = db.execute(
        select(TrackArtist.track_id)
        .join(Track, Track.id == TrackArtist.track_id)
        .where(TrackArtist.artist_id.in_(artist_ids))
        .order_by(Track.popularity.desc())
        .limit(limit * 4)
    ).all()
    return [r[0] for r in rows]


def _tracks_by_tags(db: Session, tags: list[str], limit: int) -> list[str]:
    if not tags:
        return []
    rows = db.execute(
        select(EntityTag.entity_id, func.sum(EntityTag.count).label("w"))
        .where(EntityTag.entity_type == "track", EntityTag.tag.in_(tags))
        .group_by(EntityTag.entity_id)
        .order_by(desc("w"))
        .limit(limit * 4)
    ).all()
    return [r[0] for r in rows]


def _artist_name(db: Session, artist_id: str) -> str | None:
    a = db.get(Artist, artist_id)
    return a.name if a else None


def home_shelves(db: Session, user_id: str, profile: TasteProfile | None = None) -> list[Shelf]:
    prof = profile or build_profile(db, user_id)
    recent = _recent_track_ids(db, user_id, 60)
    recent_set = set(recent)
    excluded = prof.excluded_tracks
    shelves: list[Shelf] = []

    def ok(ids: list[str], skip_recent: bool) -> list[str]:
        return [i for i in ids if i not in excluded and not (skip_recent and i in recent_set)]

    # 1. Jump back in — recently played
    jump = _items(db, _diversify(db, ok(recent, False), 12))
    if jump:
        shelves.append(Shelf("recent", "Jump back in", jump))

    # 2. On repeat — top affinity
    top = _items(db, _diversify(db, ok(prof.top_tracks(40), False), 12))
    if top:
        shelves.append(Shelf("top", "On repeat", top))

    # 3. Because you like <top artist>
    for artist_id in prof.top_artists(3):
        name = _artist_name(db, artist_id)
        cand = _diversify(db, ok(_tracks_by_artists(db, [artist_id], 24), True), 12, per_artist=12)
        items = _items(db, cand)
        if name and len(items) >= 4:
            shelves.append(Shelf(f"artist:{artist_id}", f"Because you like {name}", items))
            break

    # 4. <tag> picks — shared-tag exploration (rediscovery-leaning)
    tags = prof.top_tags(3)
    if tags:
        cand = _diversify(db, ok(_tracks_by_tags(db, tags, 40), True), 12)
        items = _items(db, cand)
        if len(items) >= 4:
            shelves.append(Shelf(f"tag:{tags[0]}", f"More {tags[0]}", items))

    # 5. From artists you follow
    if prof.followed_artists:
        cand = _diversify(db, ok(_tracks_by_artists(db, list(prof.followed_artists), 40), True), 12)
        items = _items(db, cand)
        if items:
            shelves.append(Shelf("following", "From artists you follow", items))

    return shelves


def up_next(
    db: Session, user_id: str, seed_track_id: str | None, limit: int = 20
) -> list[TrackItem]:
    """Tracks to continue with when the queue runs out (§8.6 autoplay radio):
    shared-tag + same/related-artist candidates, ranked by affinity."""
    prof = build_profile(db, user_id)
    recent = set(_recent_track_ids(db, user_id, 40))
    excluded = prof.excluded_tracks | recent
    if seed_track_id:
        excluded.add(seed_track_id)

    candidates: list[str] = []
    seed_artists = (
        [a for (a,) in db.execute(
            select(TrackArtist.artist_id).where(TrackArtist.track_id == seed_track_id)
        ).all()]
        if seed_track_id
        else []
    )
    seed_tags = (
        [t for (t,) in db.execute(
            select(EntityTag.tag).where(
                EntityTag.entity_type == "track", EntityTag.entity_id == seed_track_id
            )
        ).all()]
        if seed_track_id
        else prof.top_tags(5)
    )
    candidates += _tracks_by_artists(db, seed_artists, 20)
    candidates += _tracks_by_tags(db, seed_tags, 40)
    candidates += prof.top_tracks(40)

    ranked = sorted(
        {c for c in candidates if c not in excluded},
        key=lambda t: -prof.track_affinity.get(t, 0.0),
    )
    return _items(db, _diversify(db, ranked, limit))
