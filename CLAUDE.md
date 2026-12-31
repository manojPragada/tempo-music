# Conventions for Claude Code (Tempo)

See `PLAN.md` for the full spec. Build phase by phase; don't start a phase until
the previous phase's ✅ acceptance criteria pass.

## Rules

- Decisions marked 🔒 in `PLAN.md` are fixed. Ask before changing them.
- **Compliance (hard):** never add code that downloads or extracts YouTube media
  (no yt-dlp, no stream-URL extraction), hides or shrinks the player below
  200×200 px, overlays the player, blocks ads, or stores YouTube-sourced text
  beyond 30 days. Never derive tags, keywords or embeddings from YouTube text.
- `Referrer-Policy` must stay `strict-origin-when-cross-origin` (never
  `no-referrer`), or the embed fails with error 153.
- No sign-up route exists; users are created only via `python -m app.cli create-user`.

## Python

- `ruff` and `mypy --strict` must pass.
- Pydantic models for every request and response.
- Services hold the logic; routers stay thin.
- `ytmusicapi` is synchronous — call it via `anyio.to_thread.run_sync`.
- No network calls in tests (use `respx` fixtures).

## TypeScript

- Strict mode; no `any`.
- Feature folders under `src/features/`.
- Every data-loading component has skeleton, empty and error states.
- All animation values come from `src/design/motion.ts`.

## Workflow

- One commit per meaningful step, conventional commit messages.
- When unsure about a third-party API's current behavior (ytmusicapi,
  ListenBrainz, LRCLIB, MusicBrainz), check its docs or the installed package
  source before coding against it.
- **Provider note:** Last.fm was dropped (its API went Pro-only in 2025-12,
  breaking the $0 goal). Tags come from ListenBrainz/MusicBrainz and similarity
  from ListenBrainz lb-radio + YouTube Music related. PLAN.md still names Last.fm
  as the historical spec; the live stack is MusicBrainz + ListenBrainz. The
  Last.fm adapter is optional and off unless a key is set.

## Dev commands

- `make install` — install backend (uv) + frontend (npm) deps
- `make dev-backend` / `make dev-frontend` — run locally (frontend proxies `/api`)
- `make lint` / `make test` — gates
- `make build` — build SPA into `backend/static`
- `make up` — docker compose (home deploy)
