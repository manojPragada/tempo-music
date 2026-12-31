"""FastAPI application factory.

Security headers (incl. the referrer policy that avoids YouTube error 153 and the
CSP that allows the YouTube embed), a uniform error shape, gzip, migrations on
startup, the auth gate, and static serving of the built frontend when present.
"""

from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import admin
from app.api import albums as albums_api
from app.api import artists as artists_api
from app.api import events as events_api
from app.api import home as home_api
from app.api import images as images_api
from app.api import library as library_api
from app.api import playlists as playlists_api
from app.api import recs as recs_api
from app.api import search as search_api
from app.api import settings as settings_api
from app.api import stats as stats_api
from app.api import tracks as tracks_api
from app.auth import routes as auth_routes
from app.brand import BRAND_NAME
from app.config import get_settings
from app.db.migrate import run_migrations

_FRONTEND_DIST = Path(__file__).resolve().parent.parent / "static"

# CSP: self + the YouTube embed and its scripts/images. connect-src stays 'self'.
_CSP = (
    "default-src 'self'; "
    "frame-src https://www.youtube.com https://www.youtube-nocookie.com; "
    "script-src 'self' https://www.youtube.com https://s.ytimg.com; "
    "img-src 'self' data: blob: https://*.ytimg.com https://*.ggpht.com "
    "https://*.googleusercontent.com; "
    "media-src 'self' https: blob:; "
    "connect-src 'self'; "
    "style-src 'self' 'unsafe-inline'; "
    "font-src 'self'; "
    "base-uri 'self'; "
    "form-action 'self'; "
    "frame-ancestors 'none'"
)


def _ensure_data_dirs() -> None:
    settings = get_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    settings.secrets_dir.mkdir(parents=True, exist_ok=True)
    with contextlib.suppress(OSError):
        settings.secrets_dir.chmod(0o700)


@contextlib.asynccontextmanager
async def _lifespan(_app: FastAPI) -> AsyncIterator[None]:
    _ensure_data_dirs()
    run_migrations()
    started = False
    if get_settings().enable_scheduler:
        from app.jobs.scheduler import start_scheduler

        start_scheduler()
        started = True
    try:
        yield
    finally:
        if started:
            from app.jobs.scheduler import shutdown_scheduler

            shutdown_scheduler()


def create_app() -> FastAPI:
    _ensure_data_dirs()
    app = FastAPI(
        title=f"{BRAND_NAME} API",
        docs_url="/api/docs",
        openapi_url="/api/openapi.json",
        lifespan=_lifespan,
    )

    app.add_middleware(GZipMiddleware, minimum_size=512)
    _install_error_handlers(app)

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        h = response.headers
        # Never no-referrer: the YouTube embed needs a Referer or it fails (error 153).
        h.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        h.setdefault("X-Content-Type-Options", "nosniff")
        h.setdefault("X-Frame-Options", "DENY")
        h.setdefault("X-Robots-Tag", "noindex, nofollow")
        h.setdefault("Content-Security-Policy", _CSP)
        h.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
        if get_settings().is_production:
            h.setdefault(
                "Strict-Transport-Security", "max-age=31536000; includeSubDomains"
            )
        return response

    app.include_router(auth_routes.router, prefix="/api")
    app.include_router(search_api.router, prefix="/api")
    app.include_router(tracks_api.router, prefix="/api")
    app.include_router(artists_api.router, prefix="/api")
    app.include_router(albums_api.router, prefix="/api")
    app.include_router(events_api.router, prefix="/api")
    app.include_router(playlists_api.router, prefix="/api")
    app.include_router(library_api.router, prefix="/api")
    app.include_router(home_api.router, prefix="/api")
    app.include_router(recs_api.router, prefix="/api")
    app.include_router(settings_api.router, prefix="/api")
    app.include_router(stats_api.router, prefix="/api")
    app.include_router(images_api.router, prefix="/api")
    app.include_router(admin.router, prefix="/api")

    @app.get("/robots.txt", include_in_schema=False)
    async def robots() -> Response:
        return Response("User-agent: *\nDisallow: /\n", media_type="text/plain")

    _mount_frontend(app)
    return app


def _install_error_handlers(app: FastAPI) -> None:
    """Uniform error shape: {"error": {code, message, retryable}}."""

    @app.exception_handler(HTTPException)
    async def _http_exc(_request: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict) and "code" in detail:
            payload = detail
        else:
            payload = {"code": "error", "message": str(detail), "retryable": False}
        return JSONResponse(
            status_code=exc.status_code, content={"error": payload}, headers=exc.headers
        )

    @app.exception_handler(RequestValidationError)
    async def _validation_exc(_request: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content={
                "error": {
                    "code": "validation_error",
                    "message": "Invalid request.",
                    "retryable": False,
                    "fields": exc.errors(),
                }
            },
        )


def _mount_frontend(app: FastAPI) -> None:
    assets = _FRONTEND_DIST / "assets"
    index = _FRONTEND_DIST / "index.html"

    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa(full_path: str) -> Response:
        if full_path.startswith("api/"):
            return JSONResponse(
                status_code=404,
                content={
                    "error": {
                        "code": "not_found",
                        "message": "No such route.",
                        "retryable": False,
                    }
                },
            )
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
