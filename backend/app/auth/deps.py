"""Auth dependencies: current user, require-user gate, and CSRF enforcement."""

from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.auth.sessions import COOKIE_NAME, resolve_session
from app.config import get_settings
from app.db.engine import get_db
from app.db.models import AuthSession, User

DbDep = Annotated[Session, Depends(get_db)]
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _error(
    code: str, message: str, status_code: int, *, retryable: bool = False
) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"code": code, "message": message, "retryable": retryable},
    )


def get_current_session(request: Request, db: DbDep) -> AuthSession | None:
    return resolve_session(db, request.cookies.get(COOKIE_NAME))


def require_session(
    session: Annotated[AuthSession | None, Depends(get_current_session)],
) -> AuthSession:
    if session is None:
        raise _error("unauthenticated", "Sign in required.", status.HTTP_401_UNAUTHORIZED)
    return session


def require_user(
    session: Annotated[AuthSession, Depends(require_session)], db: DbDep
) -> User:
    user = db.get(User, session.user_id)
    if user is None:
        raise _error("unauthenticated", "Sign in required.", status.HTTP_401_UNAUTHORIZED)
    return user


def require_admin(user: Annotated[User, Depends(require_user)]) -> User:
    if not user.is_admin:
        raise _error("forbidden", "Admin only.", status.HTTP_403_FORBIDDEN)
    return user


def csrf_protect(request: Request) -> None:
    """Reject mutating cross-site requests: require X-Tempo header + Origin match."""
    if request.method in _SAFE_METHODS:
        return
    if request.headers.get("x-tempo") != "1":
        raise _error("csrf", "Missing CSRF header.", status.HTTP_403_FORBIDDEN)
    origin = request.headers.get("origin")
    if origin is not None:
        base = get_settings().app_base_url.rstrip("/")
        if origin.rstrip("/") != base:
            raise _error("csrf", "Bad origin.", status.HTTP_403_FORBIDDEN)


def set_session_cookie(response: Response, cookie_value: str) -> None:
    settings = get_settings()
    response.set_cookie(
        COOKIE_NAME,
        cookie_value,
        max_age=settings.session_ttl_days * 86_400,
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
        path="/",
    )


def clear_session_cookie(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")


CurrentUser = Annotated[User, Depends(require_user)]
CurrentSession = Annotated[AuthSession, Depends(require_session)]
CsrfDep = Depends(csrf_protect)
