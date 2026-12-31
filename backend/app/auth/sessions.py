"""Session creation, validation and revocation.

The cookie holds ``<session_id>.<secret>``. Only ``sha256(secret)`` is stored, so
a database leak does not reveal usable tokens. Sessions roll forward: when a
session is seen and more than a day old, its expiry is extended.
"""

from __future__ import annotations

import hashlib
import secrets

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import AuthSession
from app.util.ids import new_id, now_ms

COOKIE_NAME = "tempo_sid"
_DAY_MS = 86_400_000


def _hash_secret(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def create_session(
    db: Session,
    user_id: str,
    *,
    user_agent: str | None = None,
    ip: str | None = None,
    device_label: str | None = None,
) -> str:
    """Create a session and return the cookie value ``id.secret``."""
    ttl = get_settings().session_ttl_days * _DAY_MS
    secret = secrets.token_urlsafe(32)
    sid = new_id()
    now = now_ms()
    db.add(
        AuthSession(
            id=sid,
            user_id=user_id,
            token_hash=_hash_secret(secret),
            created_at=now,
            last_seen_at=now,
            expires_at=now + ttl,
            user_agent=user_agent,
            ip=ip,
            device_label=device_label,
        )
    )
    db.flush()
    return f"{sid}.{secret}"


def resolve_session(db: Session, cookie_value: str | None) -> AuthSession | None:
    """Validate a cookie value and return the live session, rolling its expiry."""
    if not cookie_value or "." not in cookie_value:
        return None
    sid, _, secret = cookie_value.partition(".")
    sess = db.get(AuthSession, sid)
    if sess is None:
        return None
    now = now_ms()
    if sess.expires_at <= now:
        db.delete(sess)
        return None
    if not secrets.compare_digest(sess.token_hash, _hash_secret(secret)):
        return None
    # Rolling refresh when older than a day.
    if now - sess.last_seen_at > _DAY_MS:
        ttl = get_settings().session_ttl_days * _DAY_MS
        sess.last_seen_at = now
        sess.expires_at = now + ttl
    return sess


def revoke_session(db: Session, user_id: str, session_id: str) -> bool:
    sess = db.get(AuthSession, session_id)
    if sess is None or sess.user_id != user_id:
        return False
    db.delete(sess)
    return True


def revoke_other_sessions(db: Session, user_id: str, keep_session_id: str) -> None:
    db.execute(
        delete(AuthSession).where(
            AuthSession.user_id == user_id, AuthSession.id != keep_session_id
        )
    )


def list_sessions(db: Session, user_id: str) -> list[AuthSession]:
    return list(
        db.execute(
            select(AuthSession)
            .where(AuthSession.user_id == user_id)
            .order_by(AuthSession.last_seen_at.desc())
        ).scalars()
    )
