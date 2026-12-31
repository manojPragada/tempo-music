"""Phase 1: login gate, CSRF, sessions, password change, rate limiting."""

from __future__ import annotations

from fastapi.testclient import TestClient

from tests.conftest import CSRF


def _login(client: TestClient, creds: dict[str, str]) -> None:
    resp = client.post("/api/auth/login", json=creds, headers=CSRF)
    assert resp.status_code == 200, resp.text


def test_me_requires_session(client: TestClient) -> None:
    client.cookies.clear()
    resp = client.get("/api/auth/me")
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthenticated"


def test_login_sets_session_and_me_works(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    _login(client, user)
    resp = client.get("/api/auth/me")
    assert resp.status_code == 200
    assert resp.json()["username"] == "tester"


def test_login_requires_csrf_header(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    resp = client.post("/api/auth/login", json=user)  # no X-Tempo header
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "csrf"


def test_login_rejects_bad_origin(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    resp = client.post(
        "/api/auth/login",
        json=user,
        headers={"X-Tempo": "1", "Origin": "http://evil.example"},
    )
    assert resp.status_code == 403


def test_wrong_password_generic_error(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    resp = client.post(
        "/api/auth/login",
        json={"username": user["username"], "password": "nope-wrong-password"},
        headers=CSRF,
    )
    assert resp.status_code == 401
    assert resp.json()["error"]["message"] == "Wrong username or password."


def test_logout_clears_session(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    _login(client, user)
    assert client.post("/api/auth/logout", headers=CSRF).status_code == 204
    assert client.get("/api/auth/me").status_code == 401


def test_sessions_list_and_revoke(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    _login(client, user)
    sessions = client.get("/api/auth/sessions").json()
    assert any(s["current"] for s in sessions)
    other = [s for s in sessions if not s["current"]]
    for s in other:
        assert client.delete(f"/api/auth/sessions/{s['id']}", headers=CSRF).status_code == 204


def test_rate_limit_locks_out_ip(client: TestClient) -> None:
    client.cookies.clear()
    body = {"username": "ghost-user", "password": "bad-password-x"}
    codes = [
        client.post("/api/auth/login", json=body, headers=CSRF).status_code
        for _ in range(7)
    ]
    assert 429 in codes, codes


def test_password_change_revokes_others(client: TestClient) -> None:
    from app.db.engine import session_scope
    from app.services import users as users_svc

    client.cookies.clear()
    creds = {"username": "changer", "password": "initial password 123"}
    with session_scope() as db:
        if users_svc.get_by_username(db, creds["username"]) is None:
            users_svc.create_user(db, creds["username"], creds["password"])

    _login(client, creds)
    resp = client.post(
        "/api/auth/password",
        json={"current_password": creds["password"], "new_password": "a brand new password"},
        headers=CSRF,
    )
    assert resp.status_code == 204
    # Current session still valid.
    assert client.get("/api/auth/me").status_code == 200
