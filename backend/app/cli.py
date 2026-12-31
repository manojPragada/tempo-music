"""Admin CLI. There is no sign-up route; users are created here only.

    python -m app.cli create-user <username> [--admin]
    python -m app.cli reset-password <username>
    python -m app.cli list-users
    python -m app.cli seed [--user demo]      # dev: real tracks + play history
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


_SEED_QUERIES = [
    "Tame Impala The Less I Know The Better",
    "Fleetwood Mac Dreams",
    "Daft Punk Instant Crush",
    "Kendrick Lamar HUMBLE",
    "Billie Eilish ocean eyes",
    "Arctic Monkeys Do I Wanna Know",
    "The Weeknd Blinding Lights",
    "Dua Lipa Levitating",
    "Radiohead Weird Fishes",
    "Frank Ocean Pink + White",
    "Bonobo Kerala",
    "ODESZA Say My Name",
]
_SEED_PASSWORD = "tempo-demo-2026"


async def _seed_async(user_id: str) -> None:
    import random
    import time

    from sqlalchemy import select

    from app.db.models import Artist, PlayEvent, TrackSource
    from app.providers import get_search_provider
    from app.providers.base import ProviderError
    from app.services import library
    from app.services.enrichment import enrich_track
    from app.services.search import run_search
    from app.util.fracindex import keys_after

    rng = random.Random(42)
    provider = get_search_provider()

    print(f"Seeding catalog from {len(_SEED_QUERIES)} searches…")
    for q in _SEED_QUERIES:
        try:
            with session_scope() as db:
                res = await run_search(
                    db, provider, raw_q=q, filter="songs", limit=6,
                    user_id=None, force_remote=True,
                )
            print(f"  · {q[:40]:<40} {res.source} ({len(res.results)})")
        except ProviderError as exc:
            print(f"  ! {q[:40]} failed: {exc}")

    with session_scope() as db:
        track_ids = list(
            dict.fromkeys(
                db.execute(
                    select(TrackSource.track_id)
                    .where(TrackSource.playable == 1)
                    .order_by(TrackSource.id)
                ).scalars()
            )
        )
    print(f"Catalog has {len(track_ids)} playable tracks.")

    print("Enriching a subset (canonical names, tags, art)…")
    for tid in track_ids[:10]:
        try:
            await enrich_track(tid)
        except ProviderError:
            continue

    # Synthesize ~60 play events over the last 3 weeks.
    print("Synthesizing play history, likes, follows, playlists…")
    now = int(time.time() * 1000)
    with session_scope() as db:
        sources = {
            tid: db.execute(
                select(TrackSource.video_id, TrackSource.duration_ms)
                .where(TrackSource.track_id == tid)
                .order_by(TrackSource.is_primary.desc())
            ).first()
            for tid in track_ids
        }
        for _ in range(60):
            tid = rng.choice(track_ids)
            src = sources.get(tid)
            dur = (src[1] if src else None) or 210_000
            started = now - rng.randint(0, 21) * 86_400_000 - rng.randint(0, 86_400_000)
            lt = time.localtime(started / 1000)
            completed = rng.random() < 0.7
            played = dur if completed else int(dur * rng.uniform(0.1, 0.8))
            db.add(
                PlayEvent(
                    user_id=user_id, track_id=tid,
                    video_id=src[0] if src else None,
                    started_at=started, ended_at=started + played,
                    played_ms=played, duration_ms=dur,
                    end_reason="ended" if completed else "skip",
                    source="seed", hour_local=lt.tm_hour, dow_local=lt.tm_wday,
                )
            )

        for tid in track_ids[:12]:
            library.set_rating(db, user_id, tid, 1)

        artist_ids = list(db.execute(select(Artist.id).limit(5)).scalars())
        for aid in artist_ids:
            library.follow(db, user_id, aid)

    with session_scope() as db:
        for name, chunk in (("Late Night", track_ids[:8]), ("Focus", track_ids[8:16])):
            if not chunk:
                continue
            pl = library.create_playlist(db, user_id, name, "Seeded mix")
            library.add_items(db, pl, chunk)
    _ = keys_after  # (used transitively by add_items)
    print("Seed complete.")


def _seed(args: argparse.Namespace) -> int:
    import asyncio

    with session_scope() as db:
        user = users.get_by_username(db, args.user)
        if user is None:
            user = users.create_user(db, args.user, _SEED_PASSWORD, is_admin=True)
            print(f"Created user '{user.username}' (password: {_SEED_PASSWORD})")
        user_id = user.id

    asyncio.run(_seed_async(user_id))
    print(f"\nLog in as '{args.user}' / '{_SEED_PASSWORD}'.")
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

    p_seed = sub.add_parser("seed", help="dev: seed real tracks + play history")
    p_seed.add_argument("--user", default="demo", help="username to seed for")
    p_seed.set_defaults(func=_seed)

    args = parser.parse_args(argv)
    run_migrations()
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
