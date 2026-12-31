"""Admin CLI. There is no sign-up route; users are created here only.

    python -m app.cli create-user <username> [--admin]
    python -m app.cli reset-password <username>
    python -m app.cli list-users
"""

from __future__ import annotations

import argparse
import getpass
import sys

from app.auth.passwords import MIN_PASSWORD_LEN
from app.db.engine import session_scope
from app.db.migrate import run_migrations
from app.services import users


def _prompt_password() -> str:
    while True:
        pw = getpass.getpass("Password: ")
        if len(pw) < MIN_PASSWORD_LEN:
            print(f"  Password must be at least {MIN_PASSWORD_LEN} characters.", file=sys.stderr)
            continue
        if pw != getpass.getpass("Confirm password: "):
            print("  Passwords did not match.", file=sys.stderr)
            continue
        return pw


def _create_user(args: argparse.Namespace) -> int:
    pw = _prompt_password()
    with session_scope() as db:
        try:
            user = users.create_user(db, args.username, pw, is_admin=args.admin)
        except users.UserError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            return 1
        print(f"Created user '{user.username}'" + (" (admin)" if user.is_admin else ""))
    return 0


def _reset_password(args: argparse.Namespace) -> int:
    with session_scope() as db:
        user = users.get_by_username(db, args.username)
        if user is None:
            print(f"Error: no such user '{args.username}'.", file=sys.stderr)
            return 1
        pw = _prompt_password()
        users.set_password(db, user, pw)
        print(f"Password reset for '{user.username}'.")
    return 0


def _list_users(_args: argparse.Namespace) -> int:
    from sqlalchemy import select

    from app.db.models import User

    with session_scope() as db:
        rows = db.execute(select(User).order_by(User.created_at)).scalars().all()
        if not rows:
            print("(no users)")
        for u in rows:
            print(f"{u.username}{' [admin]' if u.is_admin else ''}")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="app.cli", description="Tempo admin CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_create = sub.add_parser("create-user", help="create a user")
    p_create.add_argument("username")
    p_create.add_argument("--admin", action="store_true", help="grant admin")
    p_create.set_defaults(func=_create_user)

    p_reset = sub.add_parser("reset-password", help="reset a user's password")
    p_reset.add_argument("username")
    p_reset.set_defaults(func=_reset_password)

    p_list = sub.add_parser("list-users", help="list users")
    p_list.set_defaults(func=_list_users)

    args = parser.parse_args(argv)
    run_migrations()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
