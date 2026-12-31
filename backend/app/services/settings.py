"""User settings: a typed view over the per-user JSON blob (§11, §7).

Only app-side behaviour is configurable — the embedded player exposes no quality
API, so "quality" controls artwork size, prefetch and player-size hints only.
"""

from __future__ import annotations

import json
from typing import Literal

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import UserSettings
from app.util.ids import now_ms

Quality = Literal["auto", "high", "low"]


class Settings(BaseModel):
    """Full settings document; every field has a safe default."""

    quality: Quality = "auto"
    autoplay_radio: bool = True
    crossfade_ms: int = Field(default=0, ge=0, le=12_000)
    reduce_motion: bool = False
    sleep_timer_default_min: int = Field(default=30, ge=5, le=180)


def get_settings(db: Session, user_id: str) -> Settings:
    row = db.get(UserSettings, user_id)
    if row is None:
        return Settings()
    try:
        data = json.loads(row.json)
    except json.JSONDecodeError:
        return Settings()
    return Settings.model_validate(data) if isinstance(data, dict) else Settings()


def update_settings(db: Session, user_id: str, patch: dict[str, object]) -> Settings:
    current = get_settings(db, user_id).model_dump()
    current.update({k: v for k, v in patch.items() if v is not None})
    merged = Settings.model_validate(current)  # re-validate the whole doc
    row = db.get(UserSettings, user_id)
    payload = merged.model_dump_json()
    if row is None:
        db.add(UserSettings(user_id=user_id, json=payload, updated_at=now_ms()))
    else:
        row.json = payload
        row.updated_at = now_ms()
    db.commit()
    return merged
