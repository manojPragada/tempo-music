"""User settings endpoints (§11)."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.auth.deps import CsrfDep, CurrentUser, DbDep
from app.services import settings as settings_svc
from app.services.settings import Quality, Settings

router = APIRouter(prefix="/settings", tags=["settings"])


class SettingsPatch(BaseModel):
    quality: Quality | None = None
    autoplay_radio: bool | None = None
    crossfade_ms: int | None = Field(default=None, ge=0, le=12_000)
    reduce_motion: bool | None = None
    sleep_timer_default_min: int | None = Field(default=None, ge=5, le=180)


@router.get("", response_model=Settings)
def get_settings(user: CurrentUser, db: DbDep) -> Settings:
    return settings_svc.get_settings(db, user.id)


@router.put("", response_model=Settings, dependencies=[CsrfDep])
def put_settings(body: SettingsPatch, user: CurrentUser, db: DbDep) -> Settings:
    return settings_svc.update_settings(db, user.id, body.model_dump(exclude_none=True))
