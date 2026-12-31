# Tempo

A private, login-only music web app you install to your phone's Home Screen. It
plays music through YouTube's official embedded player and builds its catalog
from YouTube Music (via `ytmusicapi`) plus open metadata (MusicBrainz, Last.fm,
Cover Art Archive, LRCLIB). Local-first search cache and a recommendation engine
built from your own listening history. Target running cost: **$0**, self-hosted.

See **[PLAN.md](./PLAN.md)** for the full spec and **[CLAUDE.md](./CLAUDE.md)**
for build conventions.

## Status

Phase 0 — scaffold. FastAPI health route + Vite/React dark-themed shell.

## Local development

Requires Python ≥ 3.11 (3.12/3.13 recommended), Node ≥ 20, and [uv](https://docs.astral.sh/uv/).

```bash
cp .env.example .env            # then edit secrets as phases need them
make install                    # backend (uv) + frontend (npm) deps

# two terminals:
make dev-backend                # FastAPI on http://localhost:8000
make dev-frontend               # Vite on http://localhost:5173 (proxies /api)
```

Open http://localhost:5173 in dev, or build and serve everything from the
backend:

```bash
make build        # SPA -> backend/static
make dev-backend  # now http://localhost:8000 serves the app + API
```

## Production (home machine + HTTPS)

```bash
docker compose up -d --build
```

Expose privately with Tailscale (`tailscale serve --https=443 http://localhost:8000`)
for a real certificate and no public exposure. HTTPS is required for the service
worker, Secure cookies and PWA install.

## Credits

Metadata and media from MusicBrainz (CC0), Last.fm, LRCLIB, Cover Art Archive,
Radio Browser, and YouTube. This project streams only through YouTube's official
embedded player and never downloads or extracts media.
