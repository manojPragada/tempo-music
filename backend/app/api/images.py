"""/img — resize proxy for artwork (§Phase 5).

Fetches only from an allow-list of art hosts, resizes with Pillow, caches to
disk, and serves immutable WebP. Never proxies YouTube media, only thumbnails.
"""

from __future__ import annotations

import hashlib
from io import BytesIO
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, Query, Response, status
from PIL import Image

from app.auth.deps import _error, require_session
from app.config import get_settings

router = APIRouter(tags=["images"])

_ALLOWED_HOSTS = (
    "ytimg.com",
    "ggpht.com",
    "googleusercontent.com",
    "coverartarchive.org",
    "archive.org",
)
_ALLOWED_WIDTHS = (64, 128, 256, 500, 1200)
_MAX_BYTES = 10 * 1024 * 1024


def _host_allowed(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return any(host == d or host.endswith("." + d) for d in _ALLOWED_HOSTS)


def _cache_dir() -> Path:
    d = get_settings().data_dir / "imgcache"
    d.mkdir(parents=True, exist_ok=True)
    return d


@router.get("/img", dependencies=[Depends(require_session)])
async def resize_image(
    url: str = Query(..., max_length=1024),
    w: int = Query(256),
) -> Response:
    if not _host_allowed(url):
        raise _error("forbidden_host", "Image host not allowed.", status.HTTP_400_BAD_REQUEST)
    width = min(_ALLOWED_WIDTHS, key=lambda s: abs(s - w))

    key = hashlib.sha256(f"{url}|{width}|webp".encode()).hexdigest()
    path = _cache_dir() / f"{key}.webp"
    headers = {"Cache-Control": "public, max-age=31536000, immutable"}

    if path.exists():
        return Response(path.read_bytes(), media_type="image/webp", headers=headers)

    try:
        async with httpx.AsyncClient(follow_redirects=True, timeout=8.0) as client:
            resp = await client.get(url)
        resp.raise_for_status()
        raw = resp.content[:_MAX_BYTES]
        img = Image.open(BytesIO(raw)).convert("RGB")
    except (httpx.HTTPError, OSError) as exc:
        raise _error(
            "image_unavailable", "Could not fetch image.", status.HTTP_502_BAD_GATEWAY
        ) from exc

    if img.width > width:
        height = round(img.height * (width / img.width))
        img = img.resize((width, height), Image.Resampling.LANCZOS)

    out = BytesIO()
    img.save(out, "WEBP", quality=82, method=4)
    data = out.getvalue()
    path.write_bytes(data)
    return Response(data, media_type="image/webp", headers=headers)
