"""auth + user settings (Phase 1)

Revision ID: 0001
Revises:
Create Date: 2026-12-30
"""
from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column("username", sa.String(), nullable=False),
        sa.Column("password_hash", sa.String(), nullable=False),
        sa.Column("display_name", sa.String()),
        sa.Column("created_at", sa.Integer(), nullable=False),
        sa.Column("last_login_at", sa.Integer()),
        sa.Column("is_admin", sa.Integer(), server_default="0"),
    )
    op.create_index(
        "ux_users_username", "users", [sa.text("username COLLATE NOCASE")], unique=True
    )

    op.create_table(
        "auth_sessions",
        sa.Column("id", sa.String(), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(), nullable=False),
        sa.Column("created_at", sa.Integer(), nullable=False),
        sa.Column("last_seen_at", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.Integer(), nullable=False),
        sa.Column("user_agent", sa.String()),
        sa.Column("ip", sa.String()),
        sa.Column("device_label", sa.String()),
    )
    op.create_index("ix_sessions_user", "auth_sessions", ["user_id"])

    op.create_table(
        "login_attempts",
        sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True),
        sa.Column("ip", sa.String()),
        sa.Column("username", sa.String()),
        sa.Column("at", sa.Integer(), nullable=False),
        sa.Column("ok", sa.Integer(), server_default="0"),
    )
    op.create_index("ix_login_attempts_ip", "login_attempts", ["ip", "at"])
    op.create_index("ix_login_attempts_user", "login_attempts", ["username", "at"])

    op.create_table(
        "user_settings",
        sa.Column(
            "user_id",
            sa.String(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("json", sa.Text(), nullable=False, server_default="{}"),
        sa.Column("updated_at", sa.Integer(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("user_settings")
    op.drop_index("ix_login_attempts_user", table_name="login_attempts")
    op.drop_index("ix_login_attempts_ip", table_name="login_attempts")
    op.drop_table("login_attempts")
    op.drop_index("ix_sessions_user", table_name="auth_sessions")
    op.drop_table("auth_sessions")
    op.drop_index("ux_users_username", table_name="users")
    op.drop_table("users")
