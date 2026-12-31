"""enrichment: entity_tags table (Phase 5)

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-31

Note: the ``enriched_at`` columns on tracks/artists are created by the
model-based ``table.create`` in migration 0002 (these migrations snapshot the
live ORM), so this revision only adds the genuinely new entity_tags table.
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from app.db.models import EntityTag

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    bind = op.get_bind()
    EntityTag.__table__.create(bind, checkfirst=False)
    op.create_index("ix_entity_tags_entity", "entity_tags", ["entity_type", "entity_id"])
    op.create_index("ix_entity_tags_tag", "entity_tags", ["tag"])


def downgrade() -> None:
    EntityTag.__table__.drop(op.get_bind(), checkfirst=True)
