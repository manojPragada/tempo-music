# Personal Music App — Build Plan

> Working name: **Tempo** (rename freely; it's a single constant in
> `frontend/src/design/brand.ts` and `backend/app/brand.py`).
>
> Build it phase by phase. Finish each phase's acceptance criteria before
> starting the next. Decisions marked 🔒 are fixed — ask before changing them.

---

## 0. Summary

A private, login-only music web app that you install to your phone's Home
Screen. It plays music through YouTube's official embedded player and gets its
catalog from YouTube Music (via `ytmusicapi`) plus free open metadata
(MusicBrainz, Last.fm, Cover Art Archive, LRCLIB). It runs its own local-first
search cache and its own recommendation engine, built from your listening
history. The target running cost is **$0**.

### Goals
- Feels like a native music app on mobile: 60 fps gestures, shared-element
  transitions, shimmer skeletons, staggered list entrances, haptic-feeling
  micro-interactions.
- Works great on desktop too (responsive, keyboard shortcuts, media keys).
- Local-first search: every search result is saved, so repeat searches never hit YouTube.
- A recommendation engine that learns from plays, skips, likes, repeats, time of day and tags.
- Login required for everything. No public sign-up.
- A network quality setting (Auto / High / Medium / Low / Data saver).

### Non-goals (do NOT build these; they break YouTube's rules) 🔒
- No audio ripping or downloading (no yt-dlp, no stream URL extraction, no offline downloads).
- No hiding the YouTube player, shrinking it below 200×200 px, or overlaying it.
- No ad blocking or ad stripping.
- No public multi-tenant service. Personal use only (a few invited accounts).

### Hard platform facts the design must respect
1. **Quality can't be forced.** YouTube removed manual quality control from the
   IFrame API on 2019-10-24: `getPlaybackQuality`, `setPlaybackQuality` and
   `getAvailableQualityLevels` no longer work, and `suggestedQuality` is ignored.
   Our quality setting controls everything *around* the stream. Don't call removed APIs.
2. **The embedded player's viewport must be at least 200×200 px.** No overlays or
   visual changes to the player; ≥ 480×270 recommended for 16:9.
3. **Error 153** = the request has no HTTP `Referer`. Never send
   `Referrer-Policy: no-referrer`. Use `strict-origin-when-cross-origin`.
4. **iOS Home Screen apps:** expect audio to stop when the screen locks or the
   app is backgrounded. Design for "plays while open". Internet radio via a plain
   `<audio>` element may keep playing in the background — test it, treat as a bonus.
5. **The Network Information API (`navigator.connection`) does not exist in
   Safari.** Auto quality must measure bandwidth itself (§11.3).
6. **`ytmusicapi` is unofficial.** Works unauthenticated for search, radio,
   charts and song/artist pages. Account features need auth; OAuth requires your
   own Google Cloud OAuth client ID/secret (type "TVs and Limited Input devices").
   It's synchronous — run it in a thread pool. Cloud hosting IPs get blocked, so host at home.
7. **Official YouTube Data API** (optional fallback): default quota 10,000 units/day,
   100 `search.list` calls/day. Stored YouTube text must be refreshed or deleted
   after 30 days, and you may not build derived data from it. Permanent names/tags
   come from MusicBrainz or Last.fm; YouTube supplies only a video ID as a
   playback pointer (§6.3).

---

## 1. Architecture

Single process, single SQLite file, no Redis, no Postgres. One
`docker compose up` starts everything.

- **Frontend:** React 19 SPA (Vite) — UI (Tailwind + Motion + use-gesture),
  PlayerHost (always-mounted YouTube IFrame player), RadioPlayer (`<audio>`),
  Zustand stores + TanStack Query, NetworkQuality service, service worker
  (app shell + image cache; never YouTube).
- **Backend:** FastAPI (Python 3.11+) — auth, search (local FTS5 → provider
  fallback → persist), catalog, providers (ytmusic, ytdata, musicbrainz, lastfm,
  lrclib, coverart, radiobrowser; each with rate limiter + retry + circuit
  breaker + cache), events, recommender, image proxy, jobs (APScheduler).
- **DB:** SQLite (WAL) + FTS5 in `./data/`.
- Exposed privately via Tailscale (free) or Cloudflare Tunnel + Access.

---

## 2. Tech stack 🔒

| Layer | Choice |
|---|---|
| Backend | Python 3.11+, FastAPI, Uvicorn, Pydantic v2 |
| DB | SQLite (≥ 3.34 for FTS5 `trigram`), WAL, SQLAlchemy 2.x, Alembic |
| Fuzzy matching | `rapidfuzz` |
| Jobs | APScheduler (in-process) |
| HTTP client | `httpx` (async) |
| Auth | `argon2-cffi`; later `webauthn` (py_webauthn) |
| Images | Pillow (+ `pillow-avif-plugin` optional) |
| Recs math | `numpy` |
| Frontend | React 19 + TypeScript + Vite |
| Styling | Tailwind CSS + CSS variables |
| Animation | `motion` (Framer Motion) |
| Gestures | `@use-gesture/react` |
| Drag & drop | `@dnd-kit/core` + `@dnd-kit/sortable` |
| Lists | `@tanstack/react-virtual` |
| Data | `@tanstack/react-query` |
| State | `zustand` |
| Routing | `react-router` |
| PWA | `vite-plugin-pwa` (Workbox) |
| Colors | `fast-average-color` or `node-vibrant` |
| Icons | `lucide-react` |
| Tests | pytest + respx; Vitest + Testing Library; Playwright |

---

## 3. Repository layout

```
tempo/
├─ PLAN.md  CLAUDE.md  README.md  .env.example  docker-compose.yml  Dockerfile  Makefile
├─ backend/
│  ├─ pyproject.toml  alembic.ini  alembic/
│  └─ app/
│     ├─ main.py  config.py  brand.py  cli.py
│     ├─ db/        (engine, session, models.py, fts.py)
│     ├─ auth/      (routes, passwords, sessions, deps, passkeys)
│     ├─ api/       (search, tracks, artists, albums, playlists, library, events,
│     │             recs, lyrics, radio, settings, stats, images, net, admin)
│     ├─ providers/ (base, ytmusic, ytdata, musicbrainz, lastfm, lrclib,
│     │             coverart, radiobrowser)
│     ├─ services/  (search, catalog, enrichment, retention, recommender/, stats)
│     └─ jobs/scheduler.py
│  └─ tests/
├─ frontend/
│  ├─ package.json  vite.config.ts  tailwind.config.ts  index.html
│  ├─ public/  (icons, apple-touch-icon, splash, robots.txt)
│  └─ src/
│     ├─ main.tsx  App.tsx  routes.tsx
│     ├─ design/    (tokens.css, motion.ts, theme.ts, brand.ts)
│     ├─ components/ (primitives)
│     ├─ features/  (player/, search/, home/, library/, playlist/, album/,
│     │             artist/, radio/, settings/, stats/, auth/)
│     ├─ services/  (api.ts, network.ts, haptics.ts, mediaSession.ts)
│     ├─ hooks/  utils/  sw.ts
└─ ops/ (backup.sh, Caddyfile optional, tailscale/cloudflared notes)
```

---

## 4. Configuration (`.env.example`)

See `.env.example`. The backend refuses to start if `APP_SECRET` is the default
(in production) or if `ALLOW_SIGNUP=true`.

---

## 5. Data model (SQLite)

PRAGMAs on every connection: `journal_mode=WAL`, `synchronous=NORMAL`,
`foreign_keys=ON`, `busy_timeout=5000`, `temp_store=MEMORY`. Timestamps are
integer Unix ms (UTC). IDs are text ULIDs unless noted.

Core tables (Alembic 0001): users, auth_sessions, login_attempts, passkeys,
user_settings; artists, albums, tracks, track_artists, album_artists;
track_sources (YouTube video-ID pointers — may be stored indefinitely);
yt_text_cache (ephemeral YouTube text, 30-day TTL); tags, track_tags,
artist_tags, similar_artists, similar_tracks; playlists, playlist_items, ratings,
follows, user_tags; listening_sessions, play_events; search_queries,
search_history; lyrics; radio_favorites; rec_cache, rec_feedback; provider_usage,
job_runs.

FTS (Alembic 0002): `search_docs` (one row per searchable entity) with two FTS5
indexes — `fts_words` (unicode61, prefixes 2/3/4) and `fts_tri` (trigram) — kept
in sync by triggers. `aliases` holds your own search queries that led to clicking
an entity (your data — allowed, and survives the 30-day strip).

`user_settings.json` shape: quality, theme, accent, reduceMotion, haptics,
autoplayRadioWhenQueueEnds, discovery (0..1), preferAudioTracks, explicit,
lyricsAutoShow, sleepTimerDefaultMin, crossfadeSec (0..6), language, historyPaused.

---

## 6. Catalog, providers and the 30-day rule

### 6.1 Provider adapter contract (`providers/base.py`)
Each provider: token-bucket rate limiter (±20% jitter); retry with exponential
backoff (3 tries, 0.5→4 s) on 429/5xx/network, never on other 4xx; circuit
breaker (open 60 s after 5 consecutive failures; while open serve local data with
`degraded: true`); usage accounting; 8 s timeout. `ytmusicapi` runs in
`anyio.to_thread.run_sync` with max 2 concurrent.

### 6.2 Provider responsibilities
- **ytmusic:** search, suggestions, watch playlist (radio), song/album/artist
  pages, charts, moods/genres, home shelves, and (if authed) library/liked/history import.
- **ytdata (optional):** fallback search, `videos.list` text refresh (1 unit / 50 IDs).
- **musicbrainz:** canonical names, MBIDs, ISRCs, durations (1 req/s, UA required, CC0).
- **coverart:** album art at 250/500/1200 px.
- **lastfm:** similar tracks/artists, top tags, tag top tracks, track info.
- **lrclib:** synced + plain lyrics.
- **radiobrowser:** internet radio search/top/click counting.

### 6.3 The 30-day rule (`services/retention.py`) 🔒
Treat all YouTube/YTM text (titles, channel names, album names, descriptions,
thumbnail URLs) as ephemeral: store only in `yt_text_cache` or catalog rows marked
`text_source='youtube'` with `text_fetched_at`. Nightly 03:30 job: rows > 27 days
→ refresh if still in use (playlist/liked/played in last 90 days) via
`ytmusic.get_song` or batched `ytdata videos.list`, else strip (null text, delete
cache row, remove from `search_docs`). Anything > 30 days that can't be refreshed
is stripped, no exceptions. Never derive tags/keywords/embeddings from YouTube
text. Refresh-on-view when YouTube text is older than 7 days (stale-while-revalidate).
Kept forever: video/channel IDs (pointers), your queries/clicks/plays/ratings/
manual tags, and everything from MusicBrainz, Last.fm, LRCLIB, Cover Art Archive.

### 6.4 Matching YouTube results to canonical metadata (`services/catalog.py`)
1. Upsert `track_sources(video_id, kind)` — song / video / ugc.
2. Put YouTube text into `yt_text_cache`.
3. MusicBrainz match (background, 1 req/s): clean title, query recording, score
   `0.5·title_sim + 0.3·artist_sim + 0.2·duration_score` (rapidfuzz token_set_ratio;
   duration 1 within 3 s → 0 at 15 s). ≥ 0.82 → link `recording_mbid`, set canonical
   title/artists, `text_source='musicbrainz'`, enqueue art + tags. 0.65–0.82 → store
   `match_confidence`, keep YouTube text. < 0.65 → unmatched.
4. Dedupe by `recording_mbid` — attach extra video IDs as sources to one track.
5. Primary source: song > video > ugc (when `preferAudioTracks`), tie-break by
   duration closest to MusicBrainz.

### 6.5 Enrichment queue
SQLite-backed queue or APScheduler interval jobs reading flags. Idempotent:
MusicBrainz match → Last.fm top tags (count ≥ 10, normalize synonyms) → similar →
artwork → dominant color → `search_docs` rebuild.

---

## 7. Local-first search (`services/search.py`)

`GET /api/search?q=&filter=all|songs|albums|artists|playlists|videos&limit=20`

1. normalize(q): NFKC, lowercase, trim, collapse spaces, strip punctuation
   (keep & and '), strip filler ("official", "video", "lyrics", "audio", "hd", "4k").
2. LOCAL: exact cache (`search_queries`, fetched_at > now-7d) → hydrate; else FTS
   (`fts_words` prefix + `fts_tri` for len ≥ 3) → top 50 → re-rank in Python:
   `0.55·rapidfuzz + 0.15·bm25_norm + 0.15·personal_affinity + 0.10·popularity +
   0.05·recency`. If best ≥ 0.86 and ≥ 5 results → return `{source:"local"}`
   (refresh in background if cache > 7 days).
3. REMOTE (only if local isn't good enough, or user taps "Search YouTube Music"):
   `provider.search` → upsert → save `search_queries` → merge + dedupe → return
   `{source:"remote"}`.
4. Always log `search_history`; on click log clicked entity → feeds `aliases`.

Suggestions: local FTS prefix + recent queries instantly; YTM suggestions only
after 250 ms debounce when < 5 local. Responses carry `source` and `degraded`.
Client debounces 200 ms, Enter searches immediately, requests are AbortController-cancellable.

---

## 8. Recommendation engine (`services/recommender/`)

### 8.1 Signals → weights
Completed (≥80% or ≥4 min) +1.0; repeat within 24 h +1.5; like +3.0; added to
playlist +2.0; chosen from search +0.5; skip < 30 s −1.5; skip 30 s–50% −0.5;
dislike / "not interested" −5.0 (hard-exclude 90 days); "don't play artist"
hard-exclude. Time decay `affinity = Σ wᵢ·exp(-Δdaysᵢ/45)`; artist affinity summed
over tracks / sqrt(n_tracks). Recompute incrementally per event, fully nightly.

### 8.2 Taste profile
Tag vector T_user (affinity-weighted Last.fm tag weights, L2-normalized, top 200).
Context profiles per hour bucket (night/morning/afternoon/evening) and weekday/
weekend. Session co-occurrence (gap < 30 min) → item-item PMI nightly, top 50
neighbors per track in `similar_tracks(source='cooc')`.

### 8.3 Candidates (~300/request)
YTM radio (`get_watch_playlist`), Last.fm similar + their top tracks, co-occurrence
neighbors, rediscovery (high affinity not played 30+ days), tag exploration,
new releases from followed artists. Resolve lazily to a playable source.

### 8.4 Scoring
`0.30·source_score + 0.25·cos(T_track, T_user_ctx) + 0.20·artist_affinity +
0.10·cooc + 0.15·novelty(discovery)` minus penalties (played last 6h exclude /
48h −0.3; same artist as previous 2 −0.25; duration <90 s or >12 min −0.2;
ugc when official exists −0.1; explicit when hidden → exclude).

### 8.5 Diversity
MMR (λ=0.75, tag cosine + same-artist bonus), ≤ 2 tracks per artist in any 10,
smooth tag-distance flow between neighbors.

### 8.6 Products
Up Next / autoplay, song/artist radio, Daily Mixes (nightly k-means, k=3–6 by
silhouette), Discover-Weekly-style (Mondays, 30 never-played), "Because you
liked X", context shelf, explanations, feedback buttons, cold-start onboarding
(pick ≥3 artists) + optional YTM import.

### 8.7 Caching
`rec_cache` TTLs: Up Next 10 min, Home 6 h, Mixes 24 h. Precompute Home at 05:00
and on first open each day.

### 8.8 Later (phase 9)
Tag-string embeddings (MiniLM, optional, ~100 MB RAM, flagged); Thompson-sampling
bandit over candidate sources.

---

## 9. Backend API (under `/api`, JSON, session cookie required except `/auth/*`)

auth (login, logout, me, sessions, password); search + suggest + history; tracks
(get, resolve batch, source-failed); albums/artists (+ radio); home; recs
(up-next, mixes, feedback); playlists (CRUD + items + fractional reorder); library;
ratings; follows; events (play start/patch/beacon); lyrics; radio; settings; stats;
`/img` resize proxy (allow-listed hosts, disk cache, immutable); `/net/probe`;
import/ytmusic; export; `/admin/health`. Uniform errors
`{error:{code,message,retryable}}`; cursor pagination; ETags on home/playlists/
library; gzip/br.

---

## 10. Player engine (`features/player/`)

### 10.1 PlayerHost 🔒
Single `YT.Player` created once at app root and never unmounted. The iframe sits
in a fixed container moved with CSS transforms between the expanded slot (square
`min(88vw,440px)`→520 px desktop, letterboxed, no overlays, controls below) and a
docked player card ≥ 200×200, draggable, corner-snapping. Player vars:
`controls=0 playsinline=1 rel=0 enablejsapi=1 origin=<BASE> widget_referrer=<BASE>`.
Page meta + header `referrer strict-origin-when-cross-origin`. `onAutoplayBlocked`
→ "Tap to play" (iOS first play needs a user gesture).

### 10.2 State machine (`playerStore.ts`)
`idle → loading → buffering ⇄ playing ⇄ paused → ended → (next) | error →
(fallback source | skip)`. Fields: current, queue[], history[], index, shuffle,
repeat, volume, muted, position, duration, bufferedFraction, status, sleepTimer.
Shuffle = Fisher–Yates keeping original order. Prev: >3 s restart else previous.
Persist queue + position to localStorage every 5 s and on visibilitychange.

### 10.3–10.10
Poll `getCurrentTime()` every 250 ms + rAF interpolation (`transform: scaleX`).
24 px seek hit area with time bubble. Error fallbacks (100/101/150 → next source;
backend finds a replacement; pause after 3 failures). Preload data only (no hidden
standby player): metadata + decoded artwork + lyrics for next 2 (High)/1 (Medium)/0.
Volume-ramp "fade between songs" (crossfadeSec). Media Session metadata + handlers.
Keyboard shortcuts (Space, ←/→ seek, Shift+←/→ prev/next, ↑/↓ volume, L like,
/ search, Q queue, Y lyrics, M mute, ? shortcuts). Sleep timer (15/30/45/60 /
end-of-track, fade last 10 s). Event reporting: POST on first PLAYING, batched
PATCH every 30 s, final PATCH with end_reason, `sendBeacon` on pagehide;
`played_ms` counts real playing time only. Internet radio via separate `<audio>`
(HTTPS only), mutually exclusive with YouTube.

---

## 11. Network quality: Auto / High / Medium / Low / Data saver

Honest copy: YouTube chooses stream quality automatically; this setting controls
player size, artwork, preloading and effects. Never call removed APIs. Each tier
scales expanded/docked player size (down to the 200 px minimum), list/now-playing
artwork resolution, image format/quality, preload depth, blur background, lyrics
prefetch, home shelves loaded, YTM suggestions, autoplay refill count.

Auto estimator (`services/network.ts`): `navigator.connection` where present +
passive `PerformanceObserver` samples (our origin, >20 KB) + active
`/api/net/probe?size=256k` (start / online / connection.change / every 5 min
visible; skip on Low/Data saver/metered). EWMA (α=0.3) + median RTT. Tier mapping
with hysteresis (2 consecutive readings): ≥8 Mbps & RTT<150 → High; ≥2.5 → Medium;
≥0.8 → Low; else / saveData → Data saver. Show "Auto · currently Medium (~3.1 Mbps)"
with a sparkline. Record `net_tier` on play events. ≥2 buffering events in 30 s
drops a tier.

---

## 12. UI and design system

Dark-first (bg `#0B0B0F`; surfaces `#14141A/#1C1C24/#24242E`; hairlines
`rgba(255,255,255,0.06)`; text `#F5F5F7/#A1A1AA/#71717A`). Accent derived from
artwork (WCAG AA ≥4.5:1), fallback violet `#8B5CF6`, CSS var `--accent` animated
over 600 ms. Light theme mirrors tokens. Inter Variable / `system-ui`. 4 px grid;
radii 8/12/20/full. Glass (`backdrop-filter: blur(20px) saturate(1.6)`) on mini
player / tab bar / top bar, disabled in Data saver. `100dvh`, safe areas.

Screens (each with loading/empty/error/offline/degraded): Login, Home, Search,
Library, Playlist/Album, Artist, Now Playing (full-screen sheet, shared-element
transition, swipe-down dismiss, swipe next/prev), Queue, Lyrics, Radio, Stats,
Settings, Onboarding, Offline. Components checklist in §12.4 of the original spec
(Button/IconButton/Toggle/Slider/SegmentedControl/Chips/Tabs/BottomSheet/
ContextMenu/Toast/Dialog/TrackRow/Card/Shelf/Skeletons/Spinner/EmptyState/
ErrorState/Marquee/ProgressBar/Avatar/Badge/Tooltip/KeyboardShortcutsSheet).

---

## 13. Motion and touch spec

Tokens in `design/motion.ts` (dur, ease, spring presets, stagger). Animate only
`transform`/`opacity` (filter sparingly). Staggered entrances (first appearance
only, `seen` flag per route, capped 12). Page transitions (push slide+fade, back
reverse, tabs crossfade, keep scroll per route). Shared elements via `layoutId`.
Press scale 0.97. Like-button pop + particle burst. Equalizer bars on current row
(pause with playback). Gestures via `@use-gesture` (sheet drag, mini-player swipe,
swipe-to-delete, long-press menu, long-press-drag reorder, pull-to-refresh).
Haptics (`navigator.vibrate(10)`, behind setting, degrades on iOS). Reduced motion
→ opacity fades, no parallax/drift/particles. Touch hygiene
(`touch-action: manipulation`, transparent tap highlight, 44×44 targets,
`user-select: none`, passive listeners). Loading: shimmer skeletons (show only if
>150 ms, keep ≥300 ms), ring spinners, LQIP images with `img.decode()`,
optimistic UI, degraded banner.

---

## 14. PWA / Home Screen app

`manifest.webmanifest` (standalone, start_url `/?source=pwa`, icons 192/512 +
maskable). iOS apple-touch-icon, status-bar meta, viewport-fit=cover, splash.
Don't disable zoom; 16 px inputs. Detect standalone. Install hints
(iOS sheet / Android `beforeinstallprompt`). Service worker (Workbox via
vite-plugin-pwa): precache shell; runtime cache `/img/*` CacheFirst (800 entries/
30 days), `/api/home|library|playlists/*` NetworkFirst (3 s), `/api/search*`,
`/api/auth/*`, `/api/events/*` NetworkOnly; **never** cache youtube.com /
ytimg.com / googlevideo.com. Update toast → `skipWaiting`. Offline: cached library
browsable, playback disabled. On visibilitychange flush events + save state.

---

## 15. Security and "login access only" 🔒

No sign-up route. Users created only via `python -m app.cli create-user` (≥12
chars, optional `--admin`). Every route except `/login`, `/api/auth/login`,
manifest, icons and hashed assets requires a session; unauthenticated HTML
navigation gets a minimal login page. argon2id (`time_cost=3, memory=64MiB,
parallelism=2`), rehash on login. Cookie `tempo_sid=<id>.<secret>` HttpOnly;
Secure; SameSite=Lax; Path=/, 30-day rolling; DB stores only `sha256(secret)`;
revocable per device; password change revokes other sessions. CSRF: SameSite=Lax +
`X-Tempo: 1` header + Origin/Referer check vs `APP_BASE_URL`. Rate limits: login
5/min/IP + 10/hr/username (exponential lockout, constant-time, generic error),
API 120/min/session. Security headers incl. CSP (`default-src 'self'`;
`frame-src https://www.youtube.com https://www.youtube-nocookie.com`;
`script-src 'self' https://www.youtube.com https://s.ytimg.com`;
`img-src 'self' data: blob: https://i.ytimg.com https://*.ggpht.com
https://lh3.googleusercontent.com`; `media-src 'self' https: blob:`;
`connect-src 'self'`; `style-src 'self' 'unsafe-inline'`), HSTS, nosniff,
`Referrer-Policy: strict-origin-when-cross-origin`, Permissions-Policy, X-Frame-
Options DENY. `robots.txt` Disallow + `X-Robots-Tag: noindex`. Secrets: `.env` and
`data/` gitignored; YTM auth files in `data/secrets/` mode 600. Passkeys (phase 8)
via py_webauthn. Optional Cloudflare Access / Tailscale-only reachability.

---

## 16. Hosting and deployment ($0)

Run at home (always-on PC / mini PC / Pi 4/5, 2 GB+) to avoid cloud-IP blocks.
Docker Compose: `app` (multi-stage: Node build → Python runtime, Uvicorn serves
API + static, healthcheck `/api/admin/health`, `restart: unless-stopped`, volume
`./data`), optional `tailscale`/`cloudflared` sidecar. HTTPS required — Tailscale
`tailscale serve --https=443 http://localhost:8000` (free, no domain) or
Cloudflare Tunnel + Access (needs a domain). Backups: nightly `sqlite3 .backup`
(14 daily + 8 weekly), optional rclone, `/api/export` JSON. structlog JSON to
stdout, request IDs, never log cookies/passwords. `make update`. Pin `ytmusicapi`,
check weekly; `/admin/health` canary search daily.

---

## 17. Background jobs (APScheduler, local tz)

retention 03:30; enrichment every 2 min; affinity_rebuild 04:00; mixes 04:30
(Mondays discover); home_precompute 05:00; new_releases 06:00; ytmusic_canary
06:15; backup 02:30; image_cache_gc weekly; vacuum weekly (`PRAGMA optimize`;
monthly `VACUUM`).

---

## 18. Performance budgets

Lighthouse mobile: Perf ≥90, A11y ≥95, Best Practices ≥95, PWA installable.
Initial JS ≤180 KB gz (route-level code splitting; Stats/Settings/Onboarding
lazy). TTI <2.5 s on mid-range 4G. API p95 ≤150 ms local; local search ≤60 ms for
50k tracks. 60 fps during scroll/gestures (no long tasks >50 ms). Virtualize lists
>50 rows. Cap image cache; revoke blob URLs.

---

## 19. Accessibility

Accessible names (icon buttons `aria-label`). Visible accent focus rings; focus
trap + Esc in sheets/dialogs. Sliders `role="slider"` + `aria-valuetext`. Live
region announces track changes. AA contrast incl. artwork accents. Survives 200%
zoom. Reduced motion + reduced transparency respected.

---

## 20. Testing

Backend (pytest): normalization, search ranking, MB match scoring, affinity, MMR,
retention (freezegun proves nothing YouTube-sourced survives 30 days), session
auth, rate limits, CSRF; provider adapters with respx fixtures (no live calls).
Frontend (Vitest): stores (queue/shuffle/repeat/state machine), network tier
hysteresis, LRC parsing. E2E (Playwright, iPhone 15 / Pixel 8 / desktop, mocked
`YT`): login gate, search→play→mini→expand→swipe→like→add, queue reorder, offline.
Manual device checklist on real iPhone + Android.

---

## 21. Build phases

- **0 Scaffold** — monorepo, Docker, Makefile, lint/format, CI; FastAPI health;
  Vite React + Tailwind + tokens + dark theme. ✅ `docker compose up` serves at :8000; tests run.
- **1 Auth gate** — users/sessions, CLI create-user, login/logout, middleware,
  CSRF, rate limit, security headers, Login screen. ✅ every API 401 without
  session; login works on mobile; shake animation; sessions revocable.
- **2 Catalog & search** — providers base, ytmusic, catalog upsert, FTS5,
  local-first search, search UI. ✅ second identical search makes zero provider
  calls; typo search finds a cached track.
- **3 Player** — PlayerHost slots (≥200 px), state machine, queue, mini player,
  Now Playing gestures + shared element, interpolation, error fallbacks, Media
  Session, shortcuts, session restore, events. ✅ search→play on iPhone+Android;
  swipe-down smooth; play events with correct `played_ms`.
- **4 Library** — likes, playlists (fractional reorder), tabs, album/artist pages,
  context menus, toasts + Undo, optimistic updates. ✅ reorder survives reload; Undo restores.
- **5 Enrichment & 30-day rule** — MB match, Cover Art, Last.fm tags/similar,
  dominant colors, /img proxy, retention job, refresh-on-view. ✅ time-travel test
  passes; canonical names + art; artwork tints UI.
- **6 Recommendations** — affinity, tag profiles, co-occurrence, candidates,
  ranking, MMR, Up Next, radio, Home shelves, Daily Mixes, explanations, feedback,
  onboarding + OAuth import. ✅ after 50 plays Home is personalized with reasons;
  "Not interested" removes from recs.
- **7 Quality, PWA, polish** — network estimator/tiers, Settings, service worker,
  install hint, offline page, update toast, lyrics, sleep timer, fade, stats,
  radio. ✅ Lighthouse targets; Low shrinks player/images + stops prefetch;
  offline library browses.
- **8 Hardening** — passkeys, YTM import, export, backups, admin health + canary,
  Playwright, a11y + reduced-motion. ✅ all tests green; restore from backup works.
- **9 Optional** — embeddings, bandit, Year in review, smart playlists, desktop popout.

---

## 24. Defaults chosen

1. FastAPI + SQLite + React/Vite. 2. Home machine + Tailscale. 3. `ytmusicapi`
unauthenticated, **with OAuth import wired up** for liked songs + history.
4. Docked player card 200×200 floating, rules-compliant. 5. Single user + optional
invited CLI accounts; no sign-up. 6. App name **Tempo**.
