"""Personalized Home shelves (§8.6)."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.auth.deps import CurrentUser, DbDep
from app.services.catalog_read import TrackItem
from app.services.recommender.shelves import home_shelves

router = APIRouter(tags=["home"])


class ShelfOut(BaseModel):
    key: str
    title: str
    tracks: list[TrackItem]


class HomeOut(BaseModel):
    shelves: list[ShelfOut]


@router.get("/home", response_model=HomeOut)
def get_home(user: CurrentUser, db: DbDep) -> HomeOut:
    shelves = home_shelves(db, user.id)
    return HomeOut(
        shelves=[ShelfOut(key=s.key, title=s.title, tracks=s.tracks) for s in shelves]
    )
