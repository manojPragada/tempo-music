"""Admin / health endpoints."""

from __future__ import annotations

import time

from fastapi import APIRouter
from pydantic import BaseModel

from app import __version__
from app.brand import BRAND_NAME

router = APIRouter(prefix="/admin", tags=["admin"])

_STARTED_AT = time.time()


class HealthResponse(BaseModel):
    status: str
    app: str
    version: str
    uptime_s: float


@router.get("/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        app=BRAND_NAME,
        version=__version__,
        uptime_s=round(time.time() - _STARTED_AT, 3),
    )
