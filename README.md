# Auraa Proposal Portal

Client & agency proposal portal built with **React + Vite**, **FastAPI**, **fastapi-users**, **SQLAlchemy**, and **ReportLab** A4 PDF generation using bundled Unicode Noto fonts.

## Quick Start (Local, Zero Setup)

Works out of the box on a local SQLite database (`auraa_local.db`) with pre-seeded sample services and invite-based accounts — no Docker, PostgreSQL setup, or `.env` file required.

```bash
# Install dependencies once (if not already installed)
npm ci
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# Start backend + frontend together with one command:
npm run dev
```

Open **http://localhost:5173** (or **http://127.0.0.1:8000** for the built single-origin server).

With the server running, create your first one-time invitation in another terminal.
Replace the example email and name with your own.

```bash
.venv/bin/python -m backend.cli invite --role admin --email you@example.com --name "Agency administrator"
```

Open the printed link to choose your password. Use **Invite accounts** in the admin portal to invite customers. Existing accounts keep their credentials. For a database used with the previous local demo login, retire those old demo accounts before sharing access.

To start only the single-origin backend + built frontend without Vite dev mode:
```bash
npm run build
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

## Key Capabilities

- **Role & ownership enforcement:** `client` and `admin` roles are checked server-side; cookie sessions are backed by the database so logout ends access immediately.
- **Client portal (`/portal`):** Create/edit drafts (`Standard package` or `Fit to budget`), adjust quantities with fixed server-side rates, submit for review (`Draft` → `In review` → `Changes requested` → `Approved`), read admin feedback, revise & resubmit, and download the official branded PDF only after approval.
- **Admin portal (`/admin`):** Filterable review queue, editable scope/pricing, separate client-facing feedback vs. internal agency notes, service & rate catalogue management, invite generation (`/accept-invite`), and immutable approval snapshots (`approved_snapshot`) so later rate edits never change approved PDFs.

## Handover Notes

- **Replace the wordmark:** Update `Wordmark` in [src/source/ProposalWorkspace.jsx](src/source/ProposalWorkspace.jsx) and `brand_cell` in [backend/pdf.py](backend/pdf.py).
- **Edit services & rates:** Sign in as Admin and open **Admin dashboard → Service & rate catalogue**.

## Testing

```bash
npm run build
.venv/bin/pytest -v
```
The PostgreSQL end-to-end tests require `TEST_DATABASE_URL` and `pdftotext`
(from Poppler). Use a **disposable** database whose name ends with `_test`. The
tests reset its schema with Alembic before each PostgreSQL case; never point
them at a deployed, shared, or populated database. They do not use `DATABASE_URL`
as a fallback.

```bash
TEST_DATABASE_URL="postgresql+asyncpg://<user>:<pass>@127.0.0.1:5432/auraa_test" .venv/bin/pytest -v
```

## Optional PostgreSQL / Docker Configuration

If you later choose to run against PostgreSQL or containers, copy [.env.example](.env.example) to `.env`, configure `DATABASE_URL` and `AUTH_SECRET`, and run:

```bash
docker compose up -d --build
```
An example HTTPS reverse-proxy config is included in [deploy/Caddyfile.example](deploy/Caddyfile.example).
