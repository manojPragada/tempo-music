"""Phase 2: normalization, local-first cache, FTS typo tolerance, provider usage."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from sqlalchemy import delete, func, select

from app.db.engine import SessionLocal
from app.db.models import (
    Album,
    Artist,
    ProviderUsage,
    SearchDoc,
    SearchHistory,
    SearchQuery,
    Track,
    TrackSource,
    YtTextCache,
)
from app.providers.ytmusic import SearchItem
from app.services import search as search_svc
from app.services.users import create_user, get_by_username


class FakeProvider:
    """Stand-in for YtMusicProvider with a call counter and no network."""

    def __init__(self, items: list[SearchItem]) -> None:
        self._items = items
        self.calls = 0
        self.degraded = False

    async def search(self, query: str, *, filter: str = "all", limit: int = 20) -> list[SearchItem]:
        self.calls += 1
        return self._items


def _items() -> list[SearchItem]:
    return [
        SearchItem(
            type="song",
            title="Get Lucky",
            artists=[{"name": "Daft Punk", "id": "UCchannel"}],
            album={"name": "Random Access Memories", "id": "MPREb"},
            video_id="video123",
            duration_ms=369000,
            thumbnail="https://i.ytimg.com/x.jpg",
        )
    ]


@pytest.fixture
def db(client) -> Iterator:  # client fixture ensures migrations have run
    session = SessionLocal()
    for model in (
        SearchQuery, SearchHistory, SearchDoc, TrackSource, YtTextCache,
        Track, Album, Artist, ProviderUsage,
    ):
        session.execute(delete(model))
    session.commit()
    try:
        yield session
        session.commit()
    finally:
        session.close()


@pytest.fixture
def uid(db) -> str:
    user = get_by_username(db, "searcher") or create_user(db, "searcher", "search password 1")
    db.commit()
    return user.id


def test_normalize_strips_filler_and_punctuation() -> None:
    noisy = "  Daft Punk - Get Lucky (Official Video) HD "
    assert search_svc.normalize(noisy) == "daft punk get lucky"
    assert search_svc.normalize("AC/DC") == "ac dc"
    assert search_svc.normalize("rock & roll") == "rock & roll"


async def test_remote_then_cache_makes_no_second_provider_call(db, uid) -> None:
    provider = FakeProvider(_items())

    first = await search_svc.run_search(
        db, provider, raw_q="daft punk get lucky", filter="all", limit=20,
        user_id=uid, force_remote=False,
    )
    db.commit()
    assert first.source == "remote"
    assert provider.calls == 1
    assert any(r["title"] == "Get Lucky" for r in first.results)

    second = await search_svc.run_search(
        db, provider, raw_q="daft punk get lucky", filter="all", limit=20,
        user_id=uid, force_remote=False,
    )
    db.commit()
    assert second.source == "cache"
    assert provider.calls == 1  # unchanged -> zero new provider calls


async def test_typo_finds_cached_track_without_provider(db, uid) -> None:
    seed = FakeProvider(_items())
    await search_svc.run_search(
        db, seed, raw_q="daft punk get lucky", filter="all", limit=20,
        user_id=uid, force_remote=False,
    )
    db.commit()

    class Boom:
        degraded = False

        async def search(self, *a, **k):  # pragma: no cover - must not run
            raise AssertionError("provider must not be called for a local hit")

    typo = await search_svc.run_search(
        db, Boom(), raw_q="daft pnuk", filter="all", limit=20,
        user_id=uid, force_remote=False,
    )
    db.commit()
    assert typo.source in {"local", "cache"}
    assert any(r["title"] == "Get Lucky" for r in typo.results)


def test_provider_usage_recorded_by_base_call(db) -> None:
    import anyio

    from app.providers.base import Provider

    p = Provider(rps=0.0)
    p.name = "unittest-prov"

    async def ok() -> int:
        return 42

    result = anyio.run(lambda: p.call(ok, label="x"))
    assert result == 42
    calls = db.execute(
        select(func.coalesce(func.sum(ProviderUsage.calls), 0)).where(
            ProviderUsage.provider == "unittest-prov"
        )
    ).scalar_one()
    assert calls == 1
