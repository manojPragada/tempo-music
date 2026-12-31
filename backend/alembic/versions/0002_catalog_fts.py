"""catalog + FTS5 search (Phase 2)

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-30
"""
from __future__ import annotations

from collections.abc import Sequence

from alembic import op
from app.db.models import (
    Album,
    AlbumArtist,
    Artist,
    ProviderUsage,
    SearchDoc,
    SearchHistory,
    SearchQuery,
    Track,
    TrackArtist,
    TrackSource,
    YtTextCache,
)

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# ORM-managed tables created in this migration.
_TABLES = [
    Artist.__table__,
    Album.__table__,
    Track.__table__,
    TrackArtist.__table__,
    AlbumArtist.__table__,
    TrackSource.__table__,
    YtTextCache.__table__,
    SearchQuery.__table__,
    SearchHistory.__table__,
    SearchDoc.__table__,
    ProviderUsage.__table__,
]

# Two FTS5 views over search_docs: prefix search + typo-tolerant trigram.
_FTS_SQL = [
    """
    CREATE VIRTUAL TABLE fts_words USING fts5(
        title, artists, album, aliases, tags,
        content='search_docs', content_rowid='doc_id',
        tokenize="unicode61 remove_diacritics 2", prefix='2 3 4'
    )
    """,
    """
    CREATE VIRTUAL TABLE fts_tri USING fts5(
        title, artists,
        content='search_docs', content_rowid='doc_id', tokenize='trigram'
    )
    """,
    # Keep both indexes in sync with search_docs.
    """
    CREATE TRIGGER search_docs_ai AFTER INSERT ON search_docs BEGIN
        INSERT INTO fts_words(rowid, title, artists, album, aliases, tags)
            VALUES (new.doc_id, new.title, new.artists, new.album, new.aliases, new.tags);
        INSERT INTO fts_tri(rowid, title, artists)
            VALUES (new.doc_id, new.title, new.artists);
    END
    """,
    """
    CREATE TRIGGER search_docs_ad AFTER DELETE ON search_docs BEGIN
        INSERT INTO fts_words(fts_words, rowid, title, artists, album, aliases, tags)
            VALUES ('delete', old.doc_id, old.title, old.artists, old.album, old.aliases, old.tags);
        INSERT INTO fts_tri(fts_tri, rowid, title, artists)
            VALUES ('delete', old.doc_id, old.title, old.artists);
    END
    """,
    """
    CREATE TRIGGER search_docs_au AFTER UPDATE ON search_docs BEGIN
        INSERT INTO fts_words(fts_words, rowid, title, artists, album, aliases, tags)
            VALUES ('delete', old.doc_id, old.title, old.artists, old.album, old.aliases, old.tags);
        INSERT INTO fts_tri(fts_tri, rowid, title, artists)
            VALUES ('delete', old.doc_id, old.title, old.artists);
        INSERT INTO fts_words(rowid, title, artists, album, aliases, tags)
            VALUES (new.doc_id, new.title, new.artists, new.album, new.aliases, new.tags);
        INSERT INTO fts_tri(rowid, title, artists)
            VALUES (new.doc_id, new.title, new.artists);
    END
    """,
]


def upgrade() -> None:
    bind = op.get_bind()
    for table in _TABLES:
        table.create(bind, checkfirst=False)
    # Helpful indexes.
    op.create_index("ix_sources_track", "track_sources", ["track_id", "is_primary"])
    op.create_index("ix_search_history_user", "search_history", ["user_id", "at"])
    op.create_index("ix_tracks_album", "tracks", ["album_id"])
    for stmt in _FTS_SQL:
        op.execute(stmt)


def downgrade() -> None:
    for name in ("search_docs_au", "search_docs_ad", "search_docs_ai"):
        op.execute(f"DROP TRIGGER IF EXISTS {name}")
    op.execute("DROP TABLE IF EXISTS fts_tri")
    op.execute("DROP TABLE IF EXISTS fts_words")
    bind = op.get_bind()
    for table in reversed(_TABLES):
        table.drop(bind, checkfirst=True)
