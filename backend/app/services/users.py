"""User creation and password changes, shared by the API and the CLI."""

from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.auth.passwords import MIN_PASSWORD_LEN, hash_password
from app.db.models import User, UserSettings
from app.util.ids import new_id, now_ms


class UserError(ValueError):
    """Raised for invalid user operations (duplicate username, weak password)."""


def get_by_username(db: Session, username: str) -> User | None:
    stmt = select(User).where(func.lower(User.username) == username.strip().lower())
    return db.execute(stmt).scalar_one_or_none()


def create_user(
    db: Session,
    username: str,
    password: str,
    *,
    display_name: str | None = None,
    is_admin: bool = False,
) -> User:
    username = username.strip()
    if not username:
        raise UserError("Username must not be empty.")
    if len(password) < MIN_PASSWORD_LEN:
        raise UserError(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
    if get_by_username(db, username) is not None:
        raise UserError("That username is taken.")

    user = User(
        id=new_id(),
        username=username,
        password_hash=hash_password(password),
        display_name=display_name or username,
        created_at=now_ms(),
        is_admin=1 if is_admin else 0,
    )
    db.add(user)
    db.add(UserSettings(user_id=user.id, json="{}", updated_at=now_ms()))
    db.flush()
    return user


def set_password(db: Session, user: User, new_password: str) -> None:
    if len(new_password) < MIN_PASSWORD_LEN:
        raise UserError(f"Password must be at least {MIN_PASSWORD_LEN} characters.")
    user.password_hash = hash_password(new_password)
    db.flush()
