"""Play-event ingestion (§10.9). played_ms is authoritative from the client,
which counts real playing time only (excludes paused/buffering)."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Request, status
from pydantic import BaseModel, Field

from app.auth.deps import CsrfDep, CurrentUser, DbDep, _error
from app.db.models import PlayEvent
from app.util.ids import now_ms

router = APIRouter(prefix="/events", tags=["events"])


class PlayStart(BaseModel):
    track_id: str
    video_id: str | None = None
    session_id: str | None = None
    source: str | None = None
    source_ref: str | None = None
    position_in_queue: int | None = None
    repeat_of: int | None = None
    duration_ms: int | None = None
    hour_local: int | None = Field(default=None, ge=0, le=23)
    dow_local: int | None = Field(default=None, ge=0, le=6)
    net_tier: str | None = None


class PlayUpdate(BaseModel):
    played_ms: int | None = Field(default=None, ge=0)
    ended_at: int | None = None
    end_reason: str | None = None


class PlayStartOut(BaseModel):
    event_id: int


class BeaconUpdate(BaseModel):
    event_id: int
    played_ms: int | None = Field(default=None, ge=0)
    end_reason: str | None = None


@router.post("/play", response_model=PlayStartOut, dependencies=[CsrfDep])
def start_play(body: PlayStart, user: CurrentUser, db: DbDep) -> PlayStartOut:
    now = now_ms()
    local = datetime.now(UTC)
    event = PlayEvent(
        user_id=user.id,
        track_id=body.track_id,
        video_id=body.video_id,
        session_id=body.session_id,
        started_at=now,
        played_ms=0,
        duration_ms=body.duration_ms,
        source=body.source,
        source_ref=body.source_ref,
        position_in_queue=body.position_in_queue,
        repeat_of=body.repeat_of,
        hour_local=body.hour_local if body.hour_local is not None else local.hour,
        dow_local=body.dow_local if body.dow_local is not None else local.weekday(),
        net_tier=body.net_tier,
    )
    db.add(event)
    db.flush()
    return PlayStartOut(event_id=event.id)


def _apply_update(db: DbDep, user: CurrentUser, event_id: int, upd: PlayUpdate) -> None:
    event = db.get(PlayEvent, event_id)
    if event is None or event.user_id != user.id:
        raise _error("not_found", "Event not found.", status.HTTP_404_NOT_FOUND)
    if upd.played_ms is not None:
        # played_ms is monotonic; never let a late update shrink it.
        event.played_ms = max(event.played_ms, upd.played_ms)
    if upd.end_reason is not None:
        event.end_reason = upd.end_reason
        event.ended_at = upd.ended_at or now_ms()


@router.patch("/play/{event_id}", status_code=status.HTTP_204_NO_CONTENT, dependencies=[CsrfDep])
def update_play(event_id: int, body: PlayUpdate, user: CurrentUser, db: DbDep) -> None:
    _apply_update(db, user, event_id, body)


@router.post("/beacon", status_code=status.HTTP_204_NO_CONTENT)
async def beacon(request: Request, user: CurrentUser, db: DbDep) -> None:
    """navigator.sendBeacon fallback on page hide. sendBeacon cannot set the
    X-Tempo header, so this route relies on the SameSite=Lax session cookie
    (a cross-site beacon carries no cookie) rather than the CSRF header."""
    import json

    raw = await request.body()
    try:
        payload = BeaconUpdate.model_validate(json.loads(raw))
    except Exception as exc:  # noqa: BLE001
        raise _error("bad_request", "Invalid beacon.", status.HTTP_400_BAD_REQUEST) from exc
    _apply_update(
        db,
        user,
        payload.event_id,
        PlayUpdate(played_ms=payload.played_ms, end_reason=payload.end_reason),
    )
