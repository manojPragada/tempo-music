"""Enrichment (§Phase 5): match catalog tracks to MusicBrainz for canonical
names + release art, and attach permanent tags from ListenBrainz.

Compliance (🔒): tags are written only with a permanent source
(musicbrainz/listenbrainz), never derived from YouTube text.
"""

from __future__ import annotations

import re

from rapidfuzz import fuzz
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Album, EntityTag, SearchDoc, Track, TrackArtist
from app.db.models import Artist as ArtistModel
from app.providers import coverart
from app.providers.listenbrainz import ListenBrainzProvider, TagHit, get_listenbrainz
from app.providers.musicbrainz import MbCandidate, MusicBrainzProvider, get_musicbrainz
from app.util.ids import now_ms

LINK_THRESHOLD = 0.82
_DURATION_WINDOW_MS = 15_000
_MAX_TAGS = 20

# Bracketed junk commonly appended to YouTube titles.
_JUNK_RE = re.compile(
    r"\s*[\(\[][^)\]]*\b("
    r"official|video|audio|lyric|lyrics|visuali[sz]er|mv|hd|hq|4k|"
    r"remaster(ed)?|explicit|clean|color coded|performance)\b[^)\]]*[\)\]]",
    re.IGNORECASE,
)
_TOPIC_RE = re.compile(r"\s*-\s*topic\s*$", re.IGNORECASE)


def clean_title(title: str) -> str:
    """Strip '(Official Video)'-style noise so matching is accurate."""
    out = _JUNK_RE.sub("", title)
    out = _TOPIC_RE.sub("", out)
    return re.sub(r"\s{2,}", " ", out).strip() or title.strip()


def _duration_sim(a: int | None, b: int | None) -> float:
    if a is None or b is None:
        return 0.5  # neutral when unknown
    return max(0.0, 1.0 - abs(a - b) / _DURATION_WINDOW_MS)


def score_match(
    title: str, artist: str, duration_ms: int | None, cand: MbCandidate
) -> float:
    """Composite 0..1: 0.5·title + 0.3·artist + 0.2·duration (§Phase 5)."""
    t = fuzz.WRatio(title.lower(), cand.title.lower()) / 100.0
    a = fuzz.WRatio(artist.lower(), cand.artist_credit.lower()) / 100.0 if artist else 0.6
    d = _duration_sim(duration_ms, cand.length_ms)
    return 0.5 * t + 0.3 * a + 0.2 * d


async def match_recording(
    mb: MusicBrainzProvider, title: str, artist: str, duration_ms: int | None
) -> tuple[MbCandidate, float] | None:
    clean = clean_title(title)
    candidates = await mb.search_recording(clean, artist)
    best: tuple[MbCandidate, float] | None = None
    for cand in candidates:
        s = score_match(clean, artist, duration_ms, cand)
        if best is None or s > best[1]:
            best = (cand, s)
    if best is not None and best[1] >= LINK_THRESHOLD:
        return best
    return None


async def fetch_tags(lb: ListenBrainzProvider, recording_mbid: str) -> list[TagHit]:
    tags = await lb.recording_tags([recording_mbid])
    return tags.get(recording_mbid, [])


# --- DB side (sync, no network — unit-testable) ----------------------------- #


def _artist_string(db: Session, track_id: str) -> str:
    rows = db.execute(
        select(ArtistModel.name)
        .join(TrackArtist, TrackArtist.artist_id == ArtistModel.id)
        .where(TrackArtist.track_id == track_id)
        .order_by(TrackArtist.position)
    ).scalars()
    return ", ".join(n for n in rows if n)


def _link_album(db: Session, track: Track, cand: MbCandidate, now: int) -> None:
    if not cand.release_group_mbid:
        return
    album = db.scalar(
        select(Album).where(Album.release_group_mbid == cand.release_group_mbid)
    )
    if album is None:
        album = Album(
            release_group_mbid=cand.release_group_mbid,
            release_mbid=cand.release_mbid,
            text_source="musicbrainz",
            text_fetched_at=now,
        )
        db.add(album)
        db.flush()
    if not album.artwork_url:
        album.artwork_url = coverart.front_url(cand.release_group_mbid)
        album.artwork_source = "coverart"
    track.album_id = album.id


def apply_track_enrichment(
    db: Session,
    track_id: str,
    match: tuple[MbCandidate, float] | None,
    tags: list[TagHit],
    *,
    now: int | None = None,
) -> None:
    """Write a track's MusicBrainz match + ListenBrainz tags. Idempotent."""
    now = now or now_ms()
    track = db.get(Track, track_id)
    if track is None:
        return

    if match is not None and track.recording_mbid is None:
        cand, score = match
        clash = db.scalar(
            select(Track.id).where(Track.recording_mbid == cand.recording_mbid)
        )
        if clash is None:  # avoid unique-constraint collision on dedupe
            track.recording_mbid = cand.recording_mbid
            track.title = cand.title
            track.text_source = "musicbrainz"
            track.text_fetched_at = now
            track.match_confidence = score
            if cand.length_ms and not track.duration_ms:
                track.duration_ms = cand.length_ms
            _link_album(db, track, cand, now)

    for hit in tags[:_MAX_TAGS]:
        existing = db.scalar(
            select(EntityTag).where(
                EntityTag.entity_type == "track",
                EntityTag.entity_id == track_id,
                EntityTag.tag == hit.tag,
            )
        )
        if existing is None:
            db.add(
                EntityTag(
                    entity_type="track",
                    entity_id=track_id,
                    tag=hit.tag,
                    count=hit.count,
                    genre_mbid=hit.genre_mbid,
                    source="listenbrainz",
                    at=now,
                )
            )
        else:
            existing.count = hit.count

    track.enriched_at = now
    _sync_search_doc(db, track, tags)


def _sync_search_doc(db: Session, track: Track, tags: list[TagHit]) -> None:
    doc = db.scalar(
        select(SearchDoc).where(
            SearchDoc.entity_type == "track", SearchDoc.entity_id == track.id
        )
    )
    if doc is None:
        return
    if track.text_source == "musicbrainz" and track.title:
        doc.title = track.title
    if tags:
        doc.tags = " ".join(t.tag for t in tags[:_MAX_TAGS])
    doc.updated_at = track.enriched_at or now_ms()


async def enrich_track(track_id: str) -> bool:
    """Full pass for one track: match + tags + art. Returns True if applied."""
    from app.db.engine import session_scope

    with session_scope() as db:
        track = db.get(Track, track_id)
        if track is None:
            return False
        title = track.title or ""
        duration = track.duration_ms
        existing_mbid = track.recording_mbid
        artist = _artist_string(db, track_id)

    if not title:
        return False

    mb = get_musicbrainz()
    lb = get_listenbrainz()

    match = None
    recording_mbid = existing_mbid
    if existing_mbid is None:
        match = await match_recording(mb, title, artist, duration)
        if match is not None:
            recording_mbid = match[0].recording_mbid

    tags: list[TagHit] = []
    if recording_mbid:
        tags = await fetch_tags(lb, recording_mbid)

    with session_scope() as db:
        apply_track_enrichment(db, track_id, match, tags)
    return True
