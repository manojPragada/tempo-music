"""Test fixtures: an isolated SQLite DB per session and a logged-in client helper.

DATA_DIR is redirected to a temp dir *before* any app module is imported, so the
module-level engine points at a throwaway database.
"""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator

_TMP = tempfile.mkdtemp(prefix="tempo-test-")
os.environ.setdefault("APP_ENV", "development")
os.environ["DATA_DIR"] = _TMP
os.environ["APP_SECRET"] = "test-secret-not-the-default-value-0123456789"
os.environ["APP_BASE_URL"] = "http://testserver"
os.environ["ENABLE_SCHEDULER"] = "false"  # no background jobs during tests

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import create_app  # noqa: E402

CSRF = {"X-Tempo": "1", "Origin": "http://testserver"}


@pytest.fixture(scope="session")
def client() -> Iterator[TestClient]:
    app = create_app()
    with TestClient(app) as c:  # triggers lifespan -> migrations
        yield c


@pytest.fixture(autouse=True)
def _clean_rate_limits(client: TestClient) -> None:
    """Tests share one client IP; clear login attempts so lockout state is per-test."""
    from sqlalchemy import delete

    from app.db.engine import session_scope
    from app.db.models import LoginAttempt

    with session_scope() as db:
        db.execute(delete(LoginAttempt))


@pytest.fixture
def user(client: TestClient) -> dict[str, str]:
    """Create a user directly (no sign-up route exists) and return credentials."""
    from app.db.engine import session_scope
    from app.services import users as users_svc

    creds = {"username": "tester", "password": "correct horse battery"}
    with session_scope() as db:
        if users_svc.get_by_username(db, creds["username"]) is None:
            users_svc.create_user(db, creds["username"], creds["password"])
    return creds
