"""Authentication routes. Only these live outside the login gate."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status
from pydantic import BaseModel, Field

from app.auth import ratelimit, sessions
from app.auth.deps import (
    CsrfDep,
    CurrentSession,
    CurrentUser,
    DbDep,
    _error,
    clear_session_cookie,
    set_session_cookie,
)
from app.auth.passwords import needs_rehash, verify_password
from app.services import users
from app.util.ids import now_ms

router = APIRouter(prefix="/auth", tags=["auth"])


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=1, max_length=256)


class UserOut(BaseModel):
    id: str
    username: str
    display_name: str | None
    is_admin: bool


class SessionOut(BaseModel):
    id: str
    created_at: int
    last_seen_at: int
    expires_at: int
    user_agent: str | None
    ip: str | None
    device_label: str | None
    current: bool


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=1, max_length=256)


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


@router.post("/login", response_model=UserOut, dependencies=[CsrfDep])
def login(body: LoginRequest, request: Request, response: Response, db: DbDep) -> UserOut:
    ip = _client_ip(request)
    lock = ratelimit.check_lockout(db, ip, body.username)
    if not lock.allowed:
        response.headers["Retry-After"] = str(lock.retry_after_s)
        raise _error(
            "rate_limited",
            "Too many attempts. Try again later.",
            status.HTTP_429_TOO_MANY_REQUESTS,
            retryable=True,
        )

    user = users.get_by_username(db, body.username)
    ok = user is not None and verify_password(user.password_hash, body.password)
    ratelimit.record_attempt(ip, body.username, ok)

    if not ok or user is None:
        # Generic message; do not reveal whether the username exists.
        raise _error(
            "invalid_credentials",
            "Wrong username or password.",
            status.HTTP_401_UNAUTHORIZED,
        )

    if needs_rehash(user.password_hash):
        users.set_password(db, user, body.password)

    user.last_login_at = now_ms()
    cookie = sessions.create_session(
        db,
        user.id,
        user_agent=request.headers.get("user-agent"),
        ip=ip,
    )
    set_session_cookie(response, cookie)
    return UserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        is_admin=bool(user.is_admin),
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[CsrfDep])
def logout(session: CurrentSession, response: Response, db: DbDep) -> Response:
    sessions.revoke_session(db, session.user_id, session.id)
    clear_session_cookie(response)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> UserOut:
    return UserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        is_admin=bool(user.is_admin),
    )


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(session: CurrentSession, db: DbDep) -> list[SessionOut]:
    return [
        SessionOut(
            id=s.id,
            created_at=s.created_at,
            last_seen_at=s.last_seen_at,
            expires_at=s.expires_at,
            user_agent=s.user_agent,
            ip=s.ip,
            device_label=s.device_label,
            current=s.id == session.id,
        )
        for s in sessions.list_sessions(db, session.user_id)
    ]


@router.delete(
    "/sessions/{session_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[CsrfDep],
)
def revoke(session_id: str, session: CurrentSession, db: DbDep) -> Response:
    if not sessions.revoke_session(db, session.user_id, session_id):
        raise _error("not_found", "Session not found.", status.HTTP_404_NOT_FOUND)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT, dependencies=[CsrfDep])
def change_password(
    body: PasswordChange,
    user: CurrentUser,
    session: CurrentSession,
    response: Response,
    db: DbDep,
) -> Response:
    if not verify_password(user.password_hash, body.current_password):
        raise _error("invalid_credentials", "Current password is wrong.", status.HTTP_403_FORBIDDEN)
    try:
        users.set_password(db, user, body.new_password)
    except users.UserError as exc:
        raise _error("weak_password", str(exc), status.HTTP_422_UNPROCESSABLE_ENTITY) from exc
    # Revoke every other device; keep this one.
    sessions.revoke_other_sessions(db, user.id, session.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


UserOutDep = Annotated[UserOut, Depends(me)]
