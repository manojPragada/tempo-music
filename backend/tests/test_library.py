"""Phase 4: playlists (fractional reorder survives reload), likes, follows."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.util.fracindex import key_between, keys_after
from tests.conftest import CSRF


def _login(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    assert client.post("/api/auth/login", json=user, headers=CSRF).status_code == 200


def _make_tracks(n: int) -> list[str]:
    from app.db.engine import session_scope
    from app.db.models import Track
    from app.util.ids import now_ms

    ids: list[str] = []
    with session_scope() as db:
        for i in range(n):
            t = Track(title=f"T{i}", text_source="youtube", text_fetched_at=now_ms())
            db.add(t)
            db.flush()
            ids.append(t.id)
    return ids


def test_fracindex_between_is_strictly_ordered() -> None:
    keys = keys_after(None, 10)
    assert keys == sorted(keys)
    mid = key_between(keys[0], keys[1])
    assert keys[0] < mid < keys[1]


def test_playlist_create_add_reorder_survives_reload(
    client: TestClient, user: dict[str, str]
) -> None:
    _login(client, user)
    tracks = _make_tracks(3)

    pl = client.post("/api/playlists", json={"name": "Road trip"}, headers=CSRF).json()
    pid = pl["id"]
    added = client.post(
        f"/api/playlists/{pid}/items", json={"track_ids": tracks}, headers=CSRF
    ).json()
    assert [i["track"]["id"] for i in added] == tracks

    # Move the last item to the front (after_id=None).
    last = added[-1]
    client.patch(
        f"/api/playlists/{pid}/items/{last['item_id']}",
        json={"after_id": None},
        headers=CSRF,
    )

    # Reload: order persisted by fractional position.
    detail = client.get(f"/api/playlists/{pid}").json()
    order = [i["track"]["id"] for i in detail["items"]]
    assert order[0] == tracks[2]
    assert order == [tracks[2], tracks[0], tracks[1]]


def test_remove_item_and_delete_playlist(client: TestClient, user: dict[str, str]) -> None:
    _login(client, user)
    tracks = _make_tracks(2)
    pid = client.post("/api/playlists", json={"name": "Temp"}, headers=CSRF).json()["id"]
    items = client.post(
        f"/api/playlists/{pid}/items", json={"track_ids": tracks}, headers=CSRF
    ).json()

    assert client.delete(
        f"/api/playlists/{pid}/items/{items[0]['item_id']}", headers=CSRF
    ).status_code == 204
    detail = client.get(f"/api/playlists/{pid}").json()
    assert len(detail["items"]) == 1

    assert client.delete(f"/api/playlists/{pid}", headers=CSRF).status_code == 204
    assert client.get(f"/api/playlists/{pid}").status_code == 404


def test_like_shows_in_library_and_track(client: TestClient, user: dict[str, str]) -> None:
    _login(client, user)
    track_id = _make_tracks(1)[0]

    assert client.put(
        f"/api/ratings/{track_id}", json={"value": 1}, headers=CSRF
    ).status_code == 204
    assert client.get(f"/api/tracks/{track_id}").json()["liked"] is True

    lib = client.get("/api/library").json()
    assert any(t["id"] == track_id for t in lib["liked"])

    client.delete(f"/api/ratings/{track_id}", headers=CSRF)
    assert client.get(f"/api/tracks/{track_id}").json()["liked"] is False


def test_playlists_require_auth(client: TestClient) -> None:
    client.cookies.clear()
    assert client.get("/api/playlists").status_code == 401


@pytest.mark.parametrize("value", [1, -1])
def test_rating_values(client: TestClient, user: dict[str, str], value: int) -> None:
    _login(client, user)
    track_id = _make_tracks(1)[0]
    assert client.put(
        f"/api/ratings/{track_id}", json={"value": value}, headers=CSRF
    ).status_code == 204
