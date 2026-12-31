"""Taste profile from listening events, ratings and follows (§8.1–8.2).

Pure local computation (no network). Produces per-user affinity over tracks and
artists with 45-day exponential decay, a tag weight vector, the set of
hard-excluded tracks (disliked / "not interested"), and followed artists.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import (
    EntityTag,
    Follow,
    PlayEvent,
    Rating,
    TrackArtist,
)
from app.util.ids import now_ms

_DECAY_DAYS = 45.0
_DAY_MS = 86_400_000


def _event_weight(played_ms: int, duration_ms: int | None, end_reason: str | None) -> float:
    ratio = (played_ms / duration_ms) if duration_ms else 0.0
    skipped = end_reason in ("next", "prev", "skip")
    if end_reason == "completed" or ratio >= 0.8 or played_ms >= 240_000:
        return 1.0
    if skipped and played_ms < 30_000:
        return -1.5
    if skipped and ratio < 0.5:
        return -0.5
    return 0.2


@dataclass
class TasteProfile:
    track_affinity: dict[str, float] = field(default_factory=dict)
    artist_affinity: dict[str, float] = field(default_factory=dict)
    tag_weights: dict[str, float] = field(default_factory=dict)
    excluded_tracks: set[str] = field(default_factory=set)
    followed_artists: set[str] = field(default_factory=set)

    def top_artists(self, n: int) -> list[str]:
        return [a for a, _ in sorted(self.artist_affinity.items(), key=lambda kv: -kv[1])[:n]]

    def top_tracks(self, n: int) -> list[str]:
        return [t for t, _ in sorted(self.track_affinity.items(), key=lambda kv: -kv[1])[:n]]

    def top_tags(self, n: int) -> list[str]:
        return [t for t, _ in sorted(self.tag_weights.items(), key=lambda kv: -kv[1])[:n]]


def build_profile(db: Session, user_id: str, now: int | None = None) -> TasteProfile:
    now = now or now_ms()
    prof = TasteProfile()

    # --- play events → decayed track affinity ---
    events = db.execute(
        select(
            PlayEvent.track_id,
            PlayEvent.played_ms,
            PlayEvent.duration_ms,
            PlayEvent.end_reason,
            PlayEvent.started_at,
            PlayEvent.repeat_of,
        ).where(PlayEvent.user_id == user_id)
    ).all()
    for track_id, played_ms, duration_ms, end_reason, started_at, repeat_of in events:
        w = _event_weight(played_ms or 0, duration_ms, end_reason)
        if repeat_of:
            w += 0.5
        days = max(0.0, (now - started_at) / _DAY_MS)
        prof.track_affinity[track_id] = prof.track_affinity.get(track_id, 0.0) + w * math.exp(
            -days / _DECAY_DAYS
        )

    # --- ratings: like +3 (decayed), dislike → hard exclude ---
    for track_id, value, at in db.execute(
        select(Rating.track_id, Rating.value, Rating.at).where(Rating.user_id == user_id)
    ).all():
        if value < 0:
            prof.excluded_tracks.add(track_id)
            prof.track_affinity.pop(track_id, None)
            continue
        days = max(0.0, (now - at) / _DAY_MS)
        prof.track_affinity[track_id] = prof.track_affinity.get(track_id, 0.0) + 3.0 * math.exp(
            -days / _DECAY_DAYS
        )

    # --- artist affinity: sum of its tracks' affinity / sqrt(n) ---
    positive = {t: a for t, a in prof.track_affinity.items() if a > 0}
    if positive:
        rows = db.execute(
            select(TrackArtist.track_id, TrackArtist.artist_id).where(
                TrackArtist.track_id.in_(positive.keys())
            )
        ).all()
        sums: dict[str, float] = {}
        counts: dict[str, int] = {}
        for track_id, artist_id in rows:
            sums[artist_id] = sums.get(artist_id, 0.0) + positive[track_id]
            counts[artist_id] = counts.get(artist_id, 0) + 1
        prof.artist_affinity = {a: sums[a] / math.sqrt(counts[a]) for a in sums}

        # --- tag weights from the tracks the user likes ---
        tag_rows = db.execute(
            select(EntityTag.entity_id, EntityTag.tag, EntityTag.count).where(
                EntityTag.entity_type == "track", EntityTag.entity_id.in_(positive.keys())
            )
        ).all()
        for track_id, tag, count in tag_rows:
            prof.tag_weights[tag] = prof.tag_weights.get(tag, 0.0) + positive[track_id] * (
                count or 1
            )
        # L2-normalize, keep top 200
        if prof.tag_weights:
            norm = math.sqrt(sum(v * v for v in prof.tag_weights.values())) or 1.0
            top = sorted(prof.tag_weights.items(), key=lambda kv: -kv[1])[:200]
            prof.tag_weights = {k: v / norm for k, v in top}

    prof.followed_artists = {
        a for (a,) in db.execute(select(Follow.artist_id).where(Follow.user_id == user_id)).all()
    }
    return prof
