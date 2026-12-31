"""Phase 6: taste profile, Home shelves, Up Next, and feedback exclusion."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient

from tests.conftest import CSRF


def _new_user(client: TestClient) -> tuple[dict[str, str], str]:
    """A dedicated user so its taste profile is isolated from other tests."""
    from app.db.engine import session_scope
    from app.services import users as users_svc

    creds = {"username": f"rec-{uuid.uuid4().hex[:8]}", "password": "correct horse battery"}
    with session_scope() as db:
        u = users_svc.create_user(db, creds["username"], creds["password"])
        uid = u.id
    return creds, uid


def _login(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    assert client.post("/api/auth/login", json=user, headers=CSRF).status_code == 200


def _seed(uid: str) -> dict[str, list[str]]:
    """Two artists, several playable tracks, and a play history that clearly
    favours artist A. Returns the ids we assert against."""
    import uuid

    from app.db.engine import session_scope
    from app.db.models import (
        Artist,
        EntityTag,
        PlayEvent,
        Track,
        TrackArtist,
        TrackSource,
    )
    from app.util.ids import now_ms

    with session_scope() as db:
        a_fav = Artist(name="Fave Artist")
        a_other = Artist(name="Other Artist")
        db.add_all([a_fav, a_other])
        db.flush()

        track_ids: list[str] = []
        for i in range(8):
            artist = a_fav if i < 5 else a_other
            t = Track(title=f"Song {i}", text_source="youtube", text_fetched_at=now_ms())
            db.add(t)
            db.flush()
            db.add(TrackArtist(track_id=t.id, artist_id=artist.id, position=0))
            db.add(
                TrackSource(
                    track_id=t.id,
                    video_id=uuid.uuid4().hex[:11],
                    kind="song",
                    is_primary=1,
                    playable=1,
                )
            )
            db.add(
                EntityTag(entity_type="track", entity_id=t.id, tag="dream pop", count=5)
            )
            track_ids.append(t.id)

        now = now_ms()
        # Completed plays of the first three Fave tracks → strong positive affinity.
        for tid in track_ids[:3]:
            db.add(
                PlayEvent(
                    user_id=uid,
                    track_id=tid,
                    started_at=now - 1000,
                    played_ms=200_000,
                    duration_ms=210_000,
                    end_reason="completed",
                )
            )
        return {"fav_artist": [a_fav.id], "tracks": track_ids}


def test_profile_and_home_shelves(client: TestClient) -> None:
    creds, uid = _new_user(client)
    seed = _seed(uid)

    from app.db.engine import session_scope as scope
    from app.services.recommender.profile import build_profile

    with scope() as db:
        prof = build_profile(db, uid)
        assert prof.top_artists(1) == seed["fav_artist"]
        assert set(prof.top_tracks(3)) == set(seed["tracks"][:3])

    _login(client, creds)
    body = client.get("/api/home").json()
    keys = {s["key"] for s in body["shelves"]}
    assert "recent" in keys
    assert body["shelves"]  # at least one shelf
    # Every track carries a playable video id.
    for shelf in body["shelves"]:
        for tr in shelf["tracks"]:
            assert tr["video_id"]


def test_up_next_and_not_interested(client: TestClient) -> None:
    creds, uid = _new_user(client)
    seed = _seed(uid)

    _login(client, creds)
    seed_track = seed["tracks"][0]
    up = client.get("/api/recs/up-next", params={"seed": seed_track}).json()["tracks"]
    assert up, "up-next should return candidates"
    assert all(t["id"] != seed_track for t in up), "seed is excluded"
    target = up[0]["id"]

    # "Not interested" hard-excludes the track from future recs.
    assert (
        client.post(
            "/api/recs/feedback",
            json={"track_id": target, "kind": "not_interested"},
            headers=CSRF,
        ).status_code
        == 200
    )
    up2 = client.get("/api/recs/up-next", params={"seed": seed_track}).json()["tracks"]
    assert all(t["id"] != target for t in up2)
