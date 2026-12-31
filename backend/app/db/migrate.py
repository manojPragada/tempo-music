"""Run Alembic migrations to head programmatically (called on app startup)."""

from __future__ import annotations

from pathlib import Path

from alembic.config import Config

from alembic import command

_BACKEND_ROOT = Path(__file__).resolve().parent.parent.parent


def run_migrations() -> None:
    cfg = Config(str(_BACKEND_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(_BACKEND_ROOT / "alembic"))
    command.upgrade(cfg, "head")
