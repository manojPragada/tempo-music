"""Phase 0 smoke tests: health route and security headers."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app

client = TestClient(create_app())


def test_health_ok() -> None:
    resp = client.get("/api/admin/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["app"] == "Tempo"


def test_referrer_policy_header() -> None:
    # Must never be no-referrer, or the YouTube embed fails with error 153.
    resp = client.get("/api/admin/health")
    assert resp.headers["referrer-policy"] == "strict-origin-when-cross-origin"


def test_robots_disallow() -> None:
    resp = client.get("/robots.txt")
    assert resp.status_code == 200
    assert "Disallow: /" in resp.text
