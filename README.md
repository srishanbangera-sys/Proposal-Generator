# Auraa Media — Client & Agency Proposal Portal

Full-stack client and agency proposal portal built with **React 19 + Vite**, **FastAPI**, **fastapi-users** (cookie-backed database sessions), **SQLAlchemy 2 (async)**, and **ReportLab** A4 PDF generation using bundled Unicode Noto fonts.

It supports zero-config local execution on SQLite (`auraa_local.db`) out of the box as well as PostgreSQL + Alembic migrations and Docker deployment.

---

## Features at a Glance

- **Public Studio Landing (`/`):** Dark twilight UI with scroll-progress tracking, `IntersectionObserver` scroll reveals, 3D tilt hero folio, interactive budget-aware scoping showcase, and workspace preview dialog.
- **Invite-Only Auth & Roles (`/login`, `/accept-invite`):**
  - No public self-registration (`/api/auth/register` returns `404`).
  - Single-use SHA-256 hashed invite tokens created via CLI (`backend.cli invite`) or Admin UI (**Invite accounts**).
  - Cookie sessions (`auraa_session`, `HttpOnly`, `SameSite=Lax`) stored in the database (`accesstoken` table) so logout invalidates sessions server-side immediately.
  - Strict role & ownership boundaries (`client` vs `admin`) enforced on every API route.
- **Client Portal (`/portal`):**
  - KPI strip summarizing proposal counts (`Total`, `In review`, `Changes requested`, `Approved PDFs`) and a 4-stage `<StatusProgress />` stepper.
  - Interactive brief form with **Standard package** vs **Fit to budget** modes, adjustable deliverable quantities recalculated server-side, **Load sample**, draft saving, submission, and change-request revision.
  - Official A4 PDF download unlocks only when an admin approves the proposal.
- **Admin Review Portal (`/admin`):**
  - Searchable, filterable review queue (`Review queue`), brief & scope editor, separate **Client feedback** (`client_feedback`) vs. private **Internal agency notes** (`internal_notes` — stripped from client API responses and PDFs).
  - Approving freezes an immutable `approved_snapshot` JSON payload (scope, rates, quantities, validity date, approver name, and timestamp) so future catalogue changes never alter already-issued quotes/PDFs.
  - Live **Service & rate catalogue** editor (`is_demo` services blocked automatically when `APP_ENV=production`).

---

## Quick Start (Local Development)

No Docker, PostgreSQL installation, or `.env` file is needed locally — when `APP_ENV=development` (default) and `DATABASE_URL` is unset, the app uses local SQLite (`auraa_local.db`) and automatically initializes tables and demo services on startup.

```bash
# 1. Install dependencies (first time only)
npm install
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. Start FastAPI (:8000) + Vite (:5173) together
npm run dev
```

Open **http://localhost:5173** (Vite hot-reload UI) or **http://127.0.0.1:8000** (single-origin built frontend + API).

### Creating Your First User Accounts

With the backend configured (on a fresh `auraa_local.db` or PostgreSQL DB), generate an invite link in a terminal:

```bash
# Create an admin invite (prints a one-time /accept-invite?token=... URL)
.venv/bin/python -m backend.cli invite \
  --role admin \
  --email you@example.com \
  --name "Agency Admin"
```

Open the printed `/accept-invite?token=...` link in the browser to set your password and activate the account. Once signed in as an admin, open **Admin dashboard → Invite accounts** to invite customers (or run `backend.cli invite --role client ...`).

### Single-Origin Mode (Without Vite Dev Server)

```bash
npm run build
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

FastAPI serves `dist/` directly and falls back SPA routes (`/`, `/login`, `/accept-invite`, `/portal`, `/admin`) cleanly to `dist/index.html` while keeping `/api/*` `404` responses JSON.

---

## Project Architecture & File Map

```text
.
├── src/
│   ├── main.jsx                       # React entry point
│   ├── index.css                      # @fontsource-variable/inter + base dark canvas
│   ├── assets/proposal-workspace.webp # Workspace screenshot shown in landing modal
│   └── source/
│       ├── app.jsx                    # SPA router, LoginPage, AcceptInvitePage, ClientDashboard, Portal header
│       ├── LandingPage.jsx            # Public showcase landing page with scroll/interactive sections
│       ├── ProposalWorkspace.jsx      # Side-by-side brief editor, quantity adjusters & live preview card
│       ├── AdminDashboard.jsx         # Admin Review queue, Service & rate catalogue, Invite accounts
│       ├── StatusProgress.jsx         # 4-stage pipeline stepper (Draft → In review → Revision → Approved PDF)
│       ├── motion.js                  # IntersectionObserver reveal hook & rAF scroll/parallax tracker
│       ├── Icons.jsx                  # Inline SVG icon components
│       ├── api.js                     # Same-origin cookie fetch wrapper + protected PDF blob downloader
│       └── app.css                    # Complete layout, animation & twilight dark theme styles
├── backend/
│   ├── main.py                        # FastAPI app factory, security headers, lifespan bootstrap, SPA static server
│   ├── config.py                      # Env config (local SQLite default in dev; strict secrets/TLS in prod)
│   ├── db.py                          # Async SQLAlchemy engine/session setup (SQLite PRAGMAs + PostgreSQL pool)
│   ├── models.py                      # ORM models: User, AccessToken, Invite, CatalogueService/RateItem/Tier, Proposal
│   ├── auth.py                        # fastapi-users cookie/DB token strategy, roles, hashed invite helpers
│   ├── dev_seed.py                    # Local SQLite table creation + demo catalogue seed helper
│   ├── catalogue.py                   # Built-in demo service/rate definitions (Social Media & Landing Page)
│   ├── catalogue_store.py             # DB-backed catalogue queries & demo seeding (production filtering)
│   ├── quotes.py                      # Integer-paise deterministic pricing & budget-fit engine
│   ├── pdf.py                         # ReportLab A4 PDF template rendered from ProposalQuote / approved_snapshot
│   ├── serializers.py                 # Client-safe (strips internal_notes) & admin JSON serializers
│   ├── routes_auth.py                 # /api/auth/me, /api/auth/invites/{token}, /api/auth/accept-invite
│   ├── routes_proposals.py            # /api/services, /api/proposals/preview, /api/proposals CRUD, submit, PDF
│   ├── routes_admin.py                # /api/admin/proposals queue/edit/request-changes/approve, catalogue, invites
│   ├── cli.py                         # CLI commands: invite, seed-demo
│   └── fonts/                         # Bundled SIL OFL 1.1 NotoSans & NotoSerif fonts for Unicode (₹, Café)
├── scripts/run_local.mjs              # Concurrent runner starting FastAPI (:8000) + Vite (:5173)
├── alembic/                           # PostgreSQL Alembic migration environment & 0001_initial_portal_schema
├── tests/                             # Unit, local SQLite E2E, PostgreSQL E2E & Playwright smoke tests
├── Dockerfile & docker-compose.yml    # Multi-stage container build & PostgreSQL compose setup
└── deploy/Caddyfile.example           # Example HTTPS reverse proxy configuration
```

---

## Core API Endpoints

| Area | Endpoint | Purpose |
| :--- | :--- | :--- |
| Health | `GET /api/health` | Verifies live database connectivity (`SELECT 1`) and `APP_ENV` |
| Auth | `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/auth/me` | `fastapi-users` DB-backed cookie session lifecycle |
| Invites | `GET /api/auth/invites/{token}`, `POST /api/auth/accept-invite` | Inspect and accept one-time invite links |
| Client | `GET /api/services`, `POST /api/proposals/preview` | List active services; compute live server-side estimates |
| Proposals | `GET/POST /api/proposals`, `GET/PATCH /api/proposals/{id}`, `POST .../submit`, `GET .../pdf` | Owned draft CRUD, submit for review, and approved-only PDF export |
| Admin | `GET/PATCH /api/admin/proposals...`, `POST .../request-changes`, `POST .../approve` | Search/filter queue, edit scope/notes, return feedback, lock approved snapshot |
| Catalogue | `GET /api/admin/catalogue`, `POST/PUT /api/admin/catalogue/services...` | Manage services, item rates, tiers, and `isDemo`/`isActive` flags |
| Admin Invites | `GET/POST /api/admin/invites` | List and issue invite tokens for new client/admin accounts |

---

## Testing

```bash
# Build production frontend bundle (dist/)
npm run build

# Run unit tests + zero-config SQLite E2E tests
.venv/bin/pytest -v

# Run full suite including PostgreSQL + Alembic migration tests
TEST_DATABASE_URL="postgresql+asyncpg://<user>:<pass>@127.0.0.1:5432/<db>" .venv/bin/pytest -v
```

---

## Optional PostgreSQL, Migrations & Container Setup

Copy [.env.example](file:///home/srishan-bangera/Desktop/AuraMediaPro1/.env.example) to `.env` only when using PostgreSQL or staging/production settings:

- In `APP_ENV=production`: `DATABASE_URL`, a 32+ character `AUTH_SECRET`, and `COOKIE_SECURE=true` are enforced at startup; demo services (`is_demo=True`) remain hidden until an admin creates real rates.
- Run database migrations with `.venv/bin/alembic upgrade head`, or launch with containers via `docker compose up -d --build`.
- Terminate TLS in front of port `8000` (see [deploy/Caddyfile.example](file:///home/srishan-bangera/Desktop/AuraMediaPro1/deploy/Caddyfile.example)).
- Customize agency branding by updating `Wordmark` in [src/source/ProposalWorkspace.jsx](file:///home/srishan-bangera/Desktop/AuraMediaPro1/src/source/ProposalWorkspace.jsx) and `brand_cell` in [backend/pdf.py](file:///home/srishan-bangera/Desktop/AuraMediaPro1/backend/pdf.py).
