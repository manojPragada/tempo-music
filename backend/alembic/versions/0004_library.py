"""user library: ratings, follows, playlists (Phase 4)

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-30
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from app.db.models import Follow, Playlist, PlaylistItem, Rating

revision: str = "0004"
down_revision: str | None = "0003"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = [Rating.__table__, Follow.__table__, Playlist.__table__, PlaylistItem.__table__]


def upgrade() -> None:
    bind = op.get_bind()
    for table in _TABLES:
        table.create(bind, checkfirst=False)
    op.create_index("ix_pl_items", "playlist_items", ["playlist_id", "position"])
    op.create_index("ix_playlists_user", "playlists", ["user_id", "updated_at"])


def downgrade() -> None:
    bind = op.get_bind()
    for table in reversed(_TABLES):
        table.drop(bind, checkfirst=True)
