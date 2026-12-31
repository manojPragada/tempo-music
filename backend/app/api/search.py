"""Search API (§7, §9)."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel
from sqlalchemy import delete, select

from app.auth.deps import CsrfDep, CurrentUser, DbDep
from app.db.models import SearchDoc, SearchHistory
from app.providers import get_search_provider
from app.services import search as search_svc

router = APIRouter(prefix="/search", tags=["search"])

Filter = Literal["all", "songs", "albums", "artists", "playlists", "videos"]


class SearchResponse(BaseModel):
    source: str
    degraded: bool
    has_more_remote: bool
    results: list[dict[str, Any]]


@router.get("", response_model=SearchResponse)
async def search(
    user: CurrentUser,
    db: DbDep,
    q: str = Query(min_length=1, max_length=200),
    filter: Filter = "all",
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    remote: bool = False,
) -> SearchResponse:
    result = await search_svc.run_search(
        db,
        get_search_provider(),
        raw_q=q,
        filter=filter,
        limit=limit,
        user_id=user.id,
        force_remote=remote,
    )
    return SearchResponse(
        source=result.source,
        degraded=result.degraded,
        has_more_remote=result.has_more_remote,
        results=result.results,
    )


class Suggestion(BaseModel):
    text: str
    kind: str  # recent|entity


@router.get("/suggest", response_model=list[Suggestion])
def suggest(
    user: CurrentUser,
    db: DbDep,
    q: str = Query(min_length=1, max_length=200),
    limit: Annotated[int, Query(ge=1, le=10)] = 8,
) -> list[Suggestion]:
    norm = search_svc.normalize(q)
    out: list[Suggestion] = []
    seen: set[str] = set()

    # Recent queries by this user that start with the input.
    recents = db.execute(
        select(SearchHistory.raw_q)
        .where(SearchHistory.user_id == user.id, SearchHistory.raw_q.ilike(f"{q}%"))
        .order_by(SearchHistory.at.desc())
        .limit(limit)
    ).scalars()
    for r in recents:
        key = r.lower()
        if key not in seen:
            seen.add(key)
            out.append(Suggestion(text=r, kind="recent"))

    # Local entity titles via FTS prefix.
    if norm and len(out) < limit:
        doc_ids = search_svc._fts_doc_ids(db, norm, limit * 2)
        if doc_ids:
            docs = db.execute(
                select(SearchDoc).where(SearchDoc.doc_id.in_(doc_ids)).limit(limit * 2)
            ).scalars()
            for d in docs:
                if d.title and d.title.lower() not in seen:
                    seen.add(d.title.lower())
                    out.append(Suggestion(text=d.title, kind="entity"))
                if len(out) >= limit:
                    break
    return out[:limit]


@router.get("/suggest/remote", response_model=list[str])
async def suggest_remote(
    _user: CurrentUser, q: str = Query(min_length=1, max_length=200)
) -> list[str]:
    """YouTube Music suggestions — client calls this only after a debounce and
    when fewer than 5 local suggestions exist (§7)."""
    try:
        return await get_search_provider().suggestions(q)
    except Exception:
        return []


@router.delete("/history", status_code=204, dependencies=[CsrfDep])
def clear_history(user: CurrentUser, db: DbDep) -> None:
    db.execute(delete(SearchHistory).where(SearchHistory.user_id == user.id))
