"""Application configuration via pydantic-settings.

The backend refuses to start in production if ``APP_SECRET`` is the default
or if ``ALLOW_SIGNUP`` is true (see :func:`Settings.validate_safety`).
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEFAULT_SECRET = "change-me-64-random-bytes"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_env: str = "development"
    app_secret: str = _DEFAULT_SECRET
    app_base_url: str = "http://localhost:8000"
    data_dir: Path = Path("./data")
    session_ttl_days: int = 30
    allow_signup: bool = False
    enable_scheduler: bool = True  # background jobs (retention, etc.)

    primary_provider: str = "ytmusic"
    ytmusic_auth_file: str = ""
    ytmusic_oauth_client_id: str = ""
    ytmusic_oauth_client_secret: str = ""
    ytdata_api_key: str = ""

    # Enrichment providers (all free; Last.fm is optional and off by default).
    musicbrainz_user_agent: str = "Tempo/0.1 (you@example.com)"
    lrclib_user_agent: str = "Tempo/0.1 (personal)"
    listenbrainz_token: str = ""  # free, from listenbrainz.org/settings; relaxes rate limits
    lastfm_api_key: str = ""  # optional booster; needs a paid Pro plan since 2025-12

    musicbrainz_base: str = "https://musicbrainz.org/ws/2"
    coverart_base: str = "https://coverartarchive.org"
    listenbrainz_base: str = "https://api.listenbrainz.org"
    lrclib_base: str = "https://lrclib.net/api"

    rate_ytmusic_rps: float = 1.0
    rate_musicbrainz_rps: float = 1.0  # MusicBrainz hard limit: 1 req/s
    rate_listenbrainz_rps: float = 2.0
    rate_coverart_rps: float = 2.0
    rate_lastfm_rps: float = Field(default=4.0)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"

    @model_validator(mode="after")
    def validate_safety(self) -> Settings:
        if self.allow_signup:
            raise ValueError("ALLOW_SIGNUP must stay false; this is a private app.")
        if self.is_production and self.app_secret == _DEFAULT_SECRET:
            raise ValueError("APP_SECRET must be set to a random value in production.")
        return self

    @property
    def db_path(self) -> Path:
        return self.data_dir / "tempo.db"

    @property
    def secrets_dir(self) -> Path:
        return self.data_dir / "secrets"


@lru_cache
def get_settings() -> Settings:
    return Settings()
