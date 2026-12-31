"""Recommendations: autoplay radio (Up Next) and feedback (§8.6)."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.auth.deps import CsrfDep, CurrentUser, DbDep
from app.services import library
from app.services.catalog_read import TrackItem
from app.services.recommender.shelves import up_next

router = APIRouter(prefix="/recs", tags=["recs"])


class UpNextOut(BaseModel):
    tracks: list[TrackItem]


@router.get("/up-next", response_model=UpNextOut)
def recs_up_next(user: CurrentUser, db: DbDep, seed: str | None = None) -> UpNextOut:
    return UpNextOut(tracks=up_next(db, user.id, seed))


class FeedbackIn(BaseModel):
    track_id: str
    kind: str  # "not_interested" | "like" | "dislike"


@router.post("/feedback", dependencies=[CsrfDep])
def recs_feedback(body: FeedbackIn, user: CurrentUser, db: DbDep) -> dict[str, bool]:
    if body.kind in ("not_interested", "dislike"):
        library.set_rating(db, user.id, body.track_id, -1)
    elif body.kind == "like":
        library.set_rating(db, user.id, body.track_id, 1)
    db.commit()
    return {"ok": True}
