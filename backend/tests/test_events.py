"""Phase 3: play-event ingestion, played_ms monotonicity, source fallback."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import CSRF


def _login(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    assert client.post("/api/auth/login", json=user, headers=CSRF).status_code == 200


def _seed_track_with_two_sources(video_a: str, video_b: str) -> str:
    from app.db.engine import session_scope
    from app.db.models import Track, TrackSource
    from app.util.ids import now_ms

    with session_scope() as db:
        track = Track(title="Fallback Song", text_source="youtube", text_fetched_at=now_ms())
        db.add(track)
        db.flush()
        db.add(
            TrackSource(track_id=track.id, video_id=video_a, kind="song", is_primary=1, playable=1)
        )
        db.add(
            TrackSource(track_id=track.id, video_id=video_b, kind="video", is_primary=0, playable=1)
        )
        db.flush()
        return track.id


def test_play_event_lifecycle_and_monotonic_played_ms(
    client: TestClient, user: dict[str, str]
) -> None:
    _login(client, user)
    track_id = _seed_track_with_two_sources("vidA1", "vidB1")

    start = client.post(
        "/api/events/play",
        json={"track_id": track_id, "video_id": "vidA1", "source": "search", "duration_ms": 200000},
        headers=CSRF,
    )
    assert start.status_code == 200
    event_id = start.json()["event_id"]

    # Progress updates; a late, smaller value must not shrink played_ms.
    assert client.patch(
        f"/api/events/play/{event_id}", json={"played_ms": 30000}, headers=CSRF
    ).status_code == 204
    assert client.patch(
        f"/api/events/play/{event_id}", json={"played_ms": 10000}, headers=CSRF
    ).status_code == 204
    client.patch(
        f"/api/events/play/{event_id}",
        json={"played_ms": 190000, "end_reason": "completed"},
        headers=CSRF,
    )

    from app.db.engine import session_scope
    from app.db.models import PlayEvent

    with session_scope() as db:
        ev = db.get(PlayEvent, event_id)
        assert ev is not None
        assert ev.played_ms == 190000
        assert ev.end_reason == "completed"
        assert ev.hour_local is not None


def test_source_failed_returns_next_source(client: TestClient, user: dict[str, str]) -> None:
    _login(client, user)
    track_id = _seed_track_with_two_sources("vidA2", "vidB2")

    resp = client.post(
        f"/api/tracks/{track_id}/source-failed",
        json={"video_id": "vidA2", "code": 150},  # embedding disabled -> unplayable
        headers=CSRF,
    )
    assert resp.status_code == 200
    assert resp.json()["video_id"] == "vidB2"

    track = client.get(f"/api/tracks/{track_id}").json()
    a = next(s for s in track["sources"] if s["video_id"] == "vidA2")
    assert a["playable"] is False


def test_events_require_auth(client: TestClient) -> None:
    client.cookies.clear()
    assert client.post("/api/events/play", json={"track_id": "x"}, headers=CSRF).status_code == 401
