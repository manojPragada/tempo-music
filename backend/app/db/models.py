"""ORM models. Phase 1 defines auth + settings; later phases extend this module.

Timestamps are integer Unix ms (UTC). IDs are text ULIDs unless noted.
"""

from __future__ import annotations

from sqlalchemy import Float, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.util.ids import new_id, now_ms

# Text provenance values for catalog rows. 'youtube' text is subject to the
# 30-day retention rule (§6.3); everything else may be kept indefinitely.
TEXT_SOURCES = ("musicbrainz", "listenbrainz", "lastfm", "youtube", "user")


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String, unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    display_name: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    last_login_at: Mapped[int | None] = mapped_column(Integer)
    is_admin: Mapped[int] = mapped_column(Integer, default=0)

    sessions: Mapped[list[AuthSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    settings: Mapped[UserSettings | None] = relationship(
        back_populates="user", cascade="all, delete-orphan", uselist=False
    )


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    token_hash: Mapped[str] = mapped_column(String, nullable=False)  # sha256(secret)
    created_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    last_seen_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    expires_at: Mapped[int] = mapped_column(Integer, nullable=False)
    user_agent: Mapped[str | None] = mapped_column(String)
    ip: Mapped[str | None] = mapped_column(String)
    device_label: Mapped[str | None] = mapped_column(String)

    user: Mapped[User] = relationship(back_populates="sessions")


class LoginAttempt(Base):
    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ip: Mapped[str | None] = mapped_column(String)
    username: Mapped[str | None] = mapped_column(String)
    at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    ok: Mapped[int] = mapped_column(Integer, default=0)


class UserSettings(Base):
    __tablename__ = "user_settings"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    updated_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)

    user: Mapped[User] = relationship(back_populates="settings")


# --------------------------------------------------------------------------- #
# Catalog (Phase 2). Permanent, non-YouTube-derived text where possible.
# --------------------------------------------------------------------------- #


class Artist(Base):
    __tablename__ = "artists"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    name: Mapped[str | None] = mapped_column(String)
    sort_name: Mapped[str | None] = mapped_column(String)
    mbid: Mapped[str | None] = mapped_column(String, unique=True)
    lastfm_url: Mapped[str | None] = mapped_column(String)
    yt_channel_id: Mapped[str | None] = mapped_column(String)  # pointer only
    text_source: Mapped[str] = mapped_column(String, nullable=False, default="youtube")
    text_fetched_at: Mapped[int | None] = mapped_column(Integer)
    image_url: Mapped[str | None] = mapped_column(String)
    image_source: Mapped[str | None] = mapped_column(String)
    enriched_at: Mapped[int | None] = mapped_column(Integer)  # last enrichment pass
    created_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    updated_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)


class Album(Base):
    __tablename__ = "albums"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    title: Mapped[str | None] = mapped_column(String)
    release_group_mbid: Mapped[str | None] = mapped_column(String, unique=True)
    release_mbid: Mapped[str | None] = mapped_column(String)
    yt_browse_id: Mapped[str | None] = mapped_column(String)
    year: Mapped[int | None] = mapped_column(Integer)
    album_type: Mapped[str | None] = mapped_column(String)  # album|single|ep|compilation
    text_source: Mapped[str] = mapped_column(String, nullable=False, default="youtube")
    text_fetched_at: Mapped[int | None] = mapped_column(Integer)
    artwork_url: Mapped[str | None] = mapped_column(String)
    artwork_source: Mapped[str | None] = mapped_column(String)
    dominant_color: Mapped[str | None] = mapped_column(String)
    created_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    updated_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)


class Track(Base):
    __tablename__ = "tracks"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    title: Mapped[str | None] = mapped_column(String)  # may be NULL after 30-day strip
    recording_mbid: Mapped[str | None] = mapped_column(String, unique=True)
    isrc: Mapped[str | None] = mapped_column(String)
    album_id: Mapped[str | None] = mapped_column(ForeignKey("albums.id"))
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    explicit: Mapped[int] = mapped_column(Integer, default=0)
    track_no: Mapped[int | None] = mapped_column(Integer)
    text_source: Mapped[str] = mapped_column(String, nullable=False, default="youtube")
    text_fetched_at: Mapped[int | None] = mapped_column(Integer)
    match_confidence: Mapped[float | None] = mapped_column(Float)
    popularity: Mapped[float] = mapped_column(Float, default=0.0)
    enriched_at: Mapped[int | None] = mapped_column(Integer)  # last enrichment pass
    created_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    updated_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)

    sources: Mapped[list[TrackSource]] = relationship(
        back_populates="track", cascade="all, delete-orphan"
    )


class TrackArtist(Base):
    __tablename__ = "track_artists"

    track_id: Mapped[str] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True
    )
    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, default=0)
    role: Mapped[str] = mapped_column(String, default="main")


class AlbumArtist(Base):
    __tablename__ = "album_artists"

    album_id: Mapped[str] = mapped_column(
        ForeignKey("albums.id", ondelete="CASCADE"), primary_key=True
    )
    artist_id: Mapped[str] = mapped_column(ForeignKey("artists.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, default=0)


class TrackSource(Base):
    """YouTube video-ID playback pointers. IDs may be stored indefinitely."""

    __tablename__ = "track_sources"
    __table_args__ = (UniqueConstraint("provider", "video_id", name="ux_source_video"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    track_id: Mapped[str] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), nullable=False
    )
    provider: Mapped[str] = mapped_column(String, nullable=False, default="youtube")
    video_id: Mapped[str] = mapped_column(String, nullable=False)
    kind: Mapped[str] = mapped_column(String, nullable=False)  # song|video|ugc
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    is_primary: Mapped[int] = mapped_column(Integer, default=0)
    playable: Mapped[int] = mapped_column(Integer, default=1)
    fail_count: Mapped[int] = mapped_column(Integer, default=0)
    last_error: Mapped[int | None] = mapped_column(Integer)
    last_verified_at: Mapped[int | None] = mapped_column(Integer)

    track: Mapped[Track] = relationship(back_populates="sources")


class YtTextCache(Base):
    """Ephemeral YouTube text (30-day TTL). Kept separate for a trivial purge."""

    __tablename__ = "yt_text_cache"

    video_id: Mapped[str] = mapped_column(String, primary_key=True)
    title: Mapped[str | None] = mapped_column(String)
    channel_title: Mapped[str | None] = mapped_column(String)
    album_title: Mapped[str | None] = mapped_column(String)
    artists_json: Mapped[str | None] = mapped_column(Text)
    thumbnail_url: Mapped[str | None] = mapped_column(String)
    fetched_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)


class SearchQuery(Base):
    """Cache of your queries + result IDs only (no YouTube text)."""

    __tablename__ = "search_queries"
    __table_args__ = (
        UniqueConstraint("norm_q", "filter", "provider", name="ux_search_query"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    norm_q: Mapped[str] = mapped_column(String, nullable=False)
    filter: Mapped[str] = mapped_column(String, nullable=False, default="all")
    provider: Mapped[str] = mapped_column(String, nullable=False)
    result_ids_json: Mapped[str] = mapped_column(Text, nullable=False)
    fetched_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    hit_count: Mapped[int] = mapped_column(Integer, default=0)
    last_hit_at: Mapped[int | None] = mapped_column(Integer)


class SearchHistory(Base):
    __tablename__ = "search_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    raw_q: Mapped[str] = mapped_column(String, nullable=False)
    at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    clicked_type: Mapped[str | None] = mapped_column(String)
    clicked_id: Mapped[str | None] = mapped_column(String)


class SearchDoc(Base):
    """One denormalized row per searchable entity, fed to the FTS indexes."""

    __tablename__ = "search_docs"
    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", name="ux_search_doc"),
    )

    doc_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)  # track|artist|album
    entity_id: Mapped[str] = mapped_column(String, nullable=False)
    title: Mapped[str | None] = mapped_column(String)
    artists: Mapped[str | None] = mapped_column(String)
    album: Mapped[str | None] = mapped_column(String)
    aliases: Mapped[str | None] = mapped_column(Text)
    tags: Mapped[str | None] = mapped_column(Text)
    popularity: Mapped[float] = mapped_column(Float, default=0.0)
    updated_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)


class ProviderUsage(Base):
    __tablename__ = "provider_usage"
    __table_args__ = (
        UniqueConstraint("provider", "day", name="ux_provider_usage"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    provider: Mapped[str] = mapped_column(String, nullable=False)
    day: Mapped[str] = mapped_column(String, nullable=False)  # YYYY-MM-DD
    units: Mapped[int] = mapped_column(Integer, default=0)
    calls: Mapped[int] = mapped_column(Integer, default=0)
    errors: Mapped[int] = mapped_column(Integer, default=0)


class EntityTag(Base):
    """Genre/mood tags for a track or artist. Source is ALWAYS a permanent
    provider (musicbrainz/listenbrainz), NEVER YouTube text (🔒 §6.3)."""

    __tablename__ = "entity_tags"
    __table_args__ = (
        UniqueConstraint("entity_type", "entity_id", "tag", name="ux_entity_tag"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String, nullable=False)  # track|artist
    entity_id: Mapped[str] = mapped_column(String, nullable=False)
    tag: Mapped[str] = mapped_column(String, nullable=False)
    count: Mapped[int] = mapped_column(Integer, default=1)  # folksonomy weight
    genre_mbid: Mapped[str | None] = mapped_column(String)
    source: Mapped[str] = mapped_column(String, nullable=False, default="listenbrainz")
    at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)


# --------------------------------------------------------------------------- #
# Listening events (Phase 3) — the recommender's fuel.
# --------------------------------------------------------------------------- #


class ListeningSession(Base):
    __tablename__ = "listening_sessions"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    started_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    ended_at: Mapped[int | None] = mapped_column(Integer)
    device: Mapped[str | None] = mapped_column(String)
    context: Mapped[str | None] = mapped_column(String)


class PlayEvent(Base):
    __tablename__ = "play_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    track_id: Mapped[str] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), nullable=False
    )
    video_id: Mapped[str | None] = mapped_column(String)
    session_id: Mapped[str | None] = mapped_column(String)
    started_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    ended_at: Mapped[int | None] = mapped_column(Integer)
    played_ms: Mapped[int] = mapped_column(Integer, default=0)
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    end_reason: Mapped[str | None] = mapped_column(String)
    source: Mapped[str | None] = mapped_column(String)
    source_ref: Mapped[str | None] = mapped_column(String)
    position_in_queue: Mapped[int | None] = mapped_column(Integer)
    repeat_of: Mapped[int | None] = mapped_column(Integer)
    hour_local: Mapped[int | None] = mapped_column(Integer)
    dow_local: Mapped[int | None] = mapped_column(Integer)
    net_tier: Mapped[str | None] = mapped_column(String)


# --------------------------------------------------------------------------- #
# User library (Phase 4).
# --------------------------------------------------------------------------- #


class Rating(Base):
    __tablename__ = "ratings"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    track_id: Mapped[str] = mapped_column(
        ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True
    )
    value: Mapped[int] = mapped_column(Integer, nullable=False)  # 1 like, -1 dislike
    at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)


class Follow(Base):
    __tablename__ = "follows"

    user_id: Mapped[str] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    artist_id: Mapped[str] = mapped_column(
        ForeignKey("artists.id", ondelete="CASCADE"), primary_key=True
    )
    at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)


class Playlist(Base):
    __tablename__ = "playlists"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str] = mapped_column(String, nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    cover_track_id: Mapped[str | None] = mapped_column(String)
    kind: Mapped[str] = mapped_column(String, default="user")  # user|mix|radio_snapshot|imported
    created_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    updated_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)
    pinned: Mapped[int] = mapped_column(Integer, default=0)

    items: Mapped[list[PlaylistItem]] = relationship(
        back_populates="playlist", cascade="all, delete-orphan"
    )


class PlaylistItem(Base):
    __tablename__ = "playlist_items"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_id)
    playlist_id: Mapped[str] = mapped_column(
        ForeignKey("playlists.id", ondelete="CASCADE"), nullable=False
    )
    track_id: Mapped[str] = mapped_column(ForeignKey("tracks.id", ondelete="CASCADE"))
    position: Mapped[str] = mapped_column(String, nullable=False)  # fractional index
    added_at: Mapped[int] = mapped_column(Integer, nullable=False, default=now_ms)

    playlist: Mapped[Playlist] = relationship(back_populates="items")
