"""Cover Art Archive helpers. CAA serves release-group front art at a
predictable URL that 307-redirects to the image; the /img proxy follows it.
No API key, no per-track call needed."""

from __future__ import annotations

from app.config import get_settings

_ALLOWED_SIZES = (250, 500, 1200)


def front_url(release_group_mbid: str, *, size: int = 500) -> str:
    """URL for a release group's front cover at the nearest allowed size."""
    px = min(_ALLOWED_SIZES, key=lambda s: abs(s - size))
    base = get_settings().coverart_base.rstrip("/")
    return f"{base}/release-group/{release_group_mbid}/front-{px}"
