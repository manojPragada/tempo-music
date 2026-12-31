"""Listening stats endpoint (§7)."""

from __future__ import annotations

from fastapi import APIRouter

from app.auth.deps import CurrentUser, DbDep
from app.services.stats import Stats, build_stats

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("", response_model=Stats)
def get_stats(user: CurrentUser, db: DbDep) -> Stats:
    return build_stats(db, user.id)
