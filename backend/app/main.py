"""FastAPI application factory.

Phase 0: health route, security headers (incl. the referrer policy that avoids
YouTube error 153), gzip, and static serving of the built frontend when present.
"""

from __future__ import annotations

import contextlib
from collections.abc import Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import admin
from app.brand import BRAND_NAME
from app.config import get_settings

# Where the built frontend lands inside the Docker image (and optionally in dev).
_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "static"


def _ensure_data_dirs() -> None:
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.secrets_dir.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        settings.secrets_dir.chmod(0o700)


def create_app() -> FastAPI:
    _ensure_data_dirs()
    app = FastAPI(title=f"{BRAND_NAME} API", docs_url="/api/docs", openapi_url="/api/openapi.json")

    app.add_middleware(GZipMiddleware, minimum_size=512)

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        # strict-origin-when-cross-origin is required so the YouTube embed gets a
        # Referer and does not fail with error 153. Never use no-referrer.
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Robots-Tag", "noindex, nofollow")
        return response

    app.include_router(admin.router, prefix="/api")

    @app.get("/robots.txt", include_in_schema=False)
    async def robots() -> Response:
        return Response("User-agent: *\nDisallow: /\n", media_type="text/plain")

    _mount_frontend(app)
    return app


def _mount_frontend(app: FastAPI) -> None:
    """Serve the built SPA when it exists; otherwise return a placeholder."""
    assets = _FRONTEND_DIST / "assets"
    index = _FRONTEND_DIST / "index.html"

    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str) -> Response:
        if full_path.startswith("api/"):
            return Response(status_code=404)
        if index.is_file():
            return FileResponse(index)
        return Response(
            f"<!doctype html><title>{BRAND_NAME}</title>"
            f"<body style='background:#0B0B0F;color:#F5F5F7;font-family:system-ui;"
            f"display:grid;place-items:center;height:100dvh;margin:0'>"
            f"<main style='text-align:center'><h1>{BRAND_NAME}</h1>"
            f"<p>Backend is running. Build the frontend to see the app.</p>"
            f"<p><a style='color:#8B5CF6' href='/api/docs'>API docs</a></p></main>",
            media_type="text/html",
        )


app = create_app()
