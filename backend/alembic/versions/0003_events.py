"""listening sessions + play events (Phase 3)

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-30
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from app.db.models import ListeningSession, PlayEvent

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = [ListeningSession.__table__, PlayEvent.__table__]


def upgrade() -> None:
    bind = op.get_bind()
    for table in _TABLES:
        table.create(bind, checkfirst=False)
    op.create_index("ix_play_user_time", "play_events", ["user_id", "started_at"])
    op.create_index("ix_play_user_track", "play_events", ["user_id", "track_id"])


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(_TABLES):
        table.drop(bind, checkfirst=True)
