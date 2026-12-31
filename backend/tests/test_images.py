"""Phase 5 /img proxy: host allow-list + resize to WebP."""

from __future__ import annotations

from io import BytesIO

import httpx
import respx
from fastapi.testclient import TestClient
from PIL import Image

from app.api.images import _host_allowed
from tests.conftest import CSRF


def test_host_allowlist() -> None:
    assert _host_allowed("https://i.ytimg.com/vi/abc/hqdefault.jpg")
    assert _host_allowed("https://lh3.googleusercontent.com/x")
    assert _host_allowed("https://coverartarchive.org/release-group/rg/front-500")
    assert not _host_allowed("https://evil.example.com/x.jpg")
    assert not _host_allowed("https://notytimg.com/x.jpg")


def _png_bytes(w: int = 600, h: int = 600) -> bytes:
    buf = BytesIO()
    Image.new("RGB", (w, h), (120, 80, 200)).save(buf, "PNG")
    return buf.getvalue()


def _login(client: TestClient, user: dict[str, str]) -> None:
    client.cookies.clear()
    assert client.post("/api/auth/login", json=user, headers=CSRF).status_code == 200


def test_img_rejects_disallowed_host(client: TestClient, user: dict[str, str]) -> None:
    _login(client, user)
    r = client.get("/api/img", params={"url": "https://evil.example.com/a.jpg", "w": 128})
    assert r.status_code == 400


def test_img_requires_auth(client: TestClient) -> None:
    client.cookies.clear()
    r = client.get("/api/img", params={"url": "https://i.ytimg.com/x.jpg", "w": 128})
    assert r.status_code == 401


@respx.mock
def test_img_resizes_to_webp(client: TestClient, user: dict[str, str]) -> None:
    _login(client, user)
    url = "https://i.ytimg.com/vi/abc123/maxresdefault.jpg"
    respx.get(url).mock(return_value=httpx.Response(200, content=_png_bytes()))
    respx.route(host="testserver").pass_through()

    r = client.get("/api/img", params={"url": url, "w": 128})
    assert r.status_code == 200
    assert r.headers["content-type"] == "image/webp"
    assert "immutable" in r.headers["cache-control"]
    img = Image.open(BytesIO(r.content))
    assert img.width == 128
