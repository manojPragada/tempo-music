"""🔒 §6.3 — nothing YouTube-sourced may survive 30 days (time-travel test)."""

from __future__ import annotations

from fastapi.testclient import TestClient
from freezegun import freeze_time
from sqlalchemy import select


def test_youtube_text_stripped_after_30_days(client: TestClient) -> None:
    from app.db.engine import session_scope
    from app.db.models import Album, Artist, SearchDoc, Track, YtTextCache
    from app.services.retention import run_retention
    from app.util.ids import now_ms

    # Create everything at T0.
    with freeze_time("2026-03-01"), session_scope() as db:
        t = now_ms()
        yt_track = Track(title="RAW yt title", text_source="youtube", text_fetched_at=t)
        mb_track = Track(title="Canonical Name", text_source="musicbrainz", text_fetched_at=t)
        yt_artist = Artist(name="RAW yt artist", text_source="youtube", text_fetched_at=t)
        yt_album = Album(title="RAW yt album", text_source="youtube", text_fetched_at=t)
        db.add_all([yt_track, mb_track, yt_artist, yt_album])
        db.flush()
        yt_id, mb_id, artist_id, album_id = (
            yt_track.id, mb_track.id, yt_artist.id, yt_album.id,
        )
        db.add(YtTextCache(video_id="retention-vid", title="raw", fetched_at=t))
        db.add(
            SearchDoc(
                entity_type="track", entity_id=yt_id,
                title="RAW yt title", artists="RAW yt artist", tags="indie rock",
            )
        )

    # Jump past the 30-day limit and run the daily job.
    with freeze_time("2026-04-15"):
        stats = run_retention()

    with session_scope() as db:
        # YouTube-sourced text is gone.
        assert db.get(Track, yt_id).title is None
        assert db.get(Artist, artist_id).name is None
        assert db.get(Album, album_id).title is None
        assert db.get(YtTextCache, "retention-vid") is None
        # Permanent text is untouched.
        assert db.get(Track, mb_id).title == "Canonical Name"
        # The search index's YouTube fields are nulled, permanent tags kept.
        doc = db.scalar(select(SearchDoc).where(SearchDoc.entity_id == yt_id))
        assert doc is not None
        assert doc.title is None
        assert doc.artists is None
        assert doc.tags == "indie rock"

    assert stats.tracks_stripped >= 1
    assert stats.cache_purged >= 1


def test_fresh_youtube_text_survives(client: TestClient) -> None:
    from app.db.engine import session_scope
    from app.db.models import Track
    from app.services.retention import run_retention
    from app.util.ids import now_ms

    with freeze_time("2026-06-01"), session_scope() as db:
        fresh = Track(title="Still Fresh", text_source="youtube", text_fetched_at=now_ms())
        db.add(fresh)
        db.flush()
        fresh_id = fresh.id
        # Only 10 days later — inside the window.
    with freeze_time("2026-06-11"):
        run_retention()
    with session_scope() as db:
        assert db.get(Track, fresh_id).title == "Still Fresh"
