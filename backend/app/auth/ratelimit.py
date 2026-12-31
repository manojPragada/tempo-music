"""Login rate limiting (§15): 5/min/IP, 10/hour/username, exponential lockout.

Backed by the ``login_attempts`` table so limits survive restarts.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.db.engine import session_scope
from app.db.models import LoginAttempt
from app.util.ids import now_ms

_MINUTE_MS = 60_000
_HOUR_MS = 3_600_000
IP_PER_MIN = 5
USER_PER_HOUR = 10


@dataclass(frozen=True)
class LockStatus:
    allowed: bool
    retry_after_s: int


def _count_failures(
    db: Session, *, column: InstrumentedAttribute[Any], value: str | None, since_ms: int
) -> int:
    if value is None:
        return 0
    stmt = select(func.count()).where(
        column == value, LoginAttempt.ok == 0, LoginAttempt.at >= since_ms
    )
    return int(db.execute(stmt).scalar_one())


def check_lockout(db: Session, ip: str | None, username: str | None) -> LockStatus:
    now = now_ms()
    ip_fails = _count_failures(db, column=LoginAttempt.ip, value=ip, since_ms=now - _MINUTE_MS)
    user_fails = _count_failures(
        db,
        column=LoginAttempt.username,
        value=normalize_username(username),
        since_ms=now - _HOUR_MS,
    )

    if ip_fails >= IP_PER_MIN:
        # Exponential backoff beyond the threshold, capped at 15 minutes.
        over = ip_fails - IP_PER_MIN + 1
        retry = min(60 * (2 ** (over - 1)), 900)
        return LockStatus(allowed=False, retry_after_s=retry)
    if user_fails >= USER_PER_HOUR:
        return LockStatus(allowed=False, retry_after_s=900)
    return LockStatus(allowed=True, retry_after_s=0)


def record_attempt(ip: str | None, username: str | None, ok: bool) -> None:
    # Own transaction: the login route rolls back its request session on a failed
    # login (it raises), so the audit row must be committed independently.
    with session_scope() as db:
        db.add(
            LoginAttempt(
                ip=ip, username=normalize_username(username), at=now_ms(), ok=1 if ok else 0
            )
        )


def normalize_username(username: str | None) -> str | None:
    return username.strip().lower() if username else None
