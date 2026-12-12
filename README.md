# Auraa Proposal Generator

End-to-end local web app for generating client-ready agency proposals and downloadable A4 PDFs with deterministic server-side pricing.

## Architecture & Scope

- **Frontend (`src/source/app.jsx`, `src/source/app.css`)**: React + plain CSS interface using relative `/api` requests.
- **Backend (`backend/`)**: FastAPI service with a single demo package & rate catalogue (`backend/catalogue.py`), integer-paise pricing & package selection (`backend/quotes.py`), and an A4 ReportLab PDF renderer (`backend/pdf.py`) bundling licensed SIL OFL 1.1 Noto Unicode fonts (`backend/fonts/`) so `₹` and accented characters (`Café`) render cleanly.
- **Sample Services & Demo Rates (`backend/catalogue.py`)**:
  - **Social Media Management** (`one month`; demo rates: `₹1,000`/post, `₹1,500`/reel): `Starter` (4 posts + 2 reels = `₹7,000`), `Growth` (6 posts + 2 reels = `₹9,000`), `Standard` (8 posts + 4 reels = `₹14,000`).
  - **Website Landing Page** (`two weeks`; demo rates: `₹2,000`/section, `₹1,500`/revision round): `Starter` (3 sections + 1 revision round = `₹7,500`), `Growth` (5 sections + 2 revision rounds = `₹13,000`), `Standard` (7 sections + 3 revision rounds = `₹18,500`).
- **Package Modes & Editable Scope/Details**:
  - **Standard package** (default) quotes the service's Standard tier; **Fit to budget** selects the highest curated tier within budget (or reports the minimum tier and shortfall when none fits).
  - After generating a recommendation, whole-number deliverable quantities can be adjusted inline (recalculated on the server with fixed unit rates and resettable via **Reset to suggested package**). Client objective, delivery timeline, quote validity date, and **Next steps** carry cleanly into both preview and A4 PDF. Switching services clears service-specific edits.
- **Endpoints**:
  - `GET /api/health` — service health check
  - `GET /api/services` — available service options from the catalogue
  - `POST /api/proposals/preview` — validates inputs (`clientName`, `serviceId`, `budgetInr`, `pricingMode`) and returns the selected package, line items, grand total, reduction comparison vs. Standard, and budget delta (or ineligible-minimum details)
  - `POST /api/proposals/pdf` — builds from the same quote helper and returns a client-facing A4 PDF (`application/pdf`, `Content-Disposition: attachment`) for the selected package, intentionally omitting the client's budget and internal comparisons (returns `422` if no package fits)
- **Included Scope Only**: Deterministic local pricing and fictional sample data (`Demo Café`). Extra templates, email delivery, login, database/CRM persistence, and optional AI-generated copy are follow-up items and not wired into this release.

## Dependencies

- **Node.js** (tested on v20.18.0) & **npm**: `react`, `react-dom`, `vite`, `@vitejs/plugin-react`
- **Python** (tested on 3.10.19): `fastapi`, `uvicorn[standard]`, `reportlab`, `pytest`, `httpx` (pinned in `requirements.txt`)
- **Fonts**: `NotoSans-Regular.ttf`, `NotoSans-Bold.ttf`, `NotoSerif-Regular.ttf`, `NotoSerif-Bold.ttf` bundled in `backend/fonts/` (licensed under SIL OFL 1.1; see `backend/fonts/OFL-copyright.txt`)

## Setup & Install

1. Install frontend dependencies:
   ```bash
   npm install
   ```
2. Create the Python virtual environment and install backend dependencies:
   ```bash
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   ```

## Running the App

### Local Development (Vite Proxy -> FastAPI)

Start the backend API and Vite dev server in two terminals. Vite proxies `/api/*` requests to `http://127.0.0.1:8000` (`vite.config.js`).

```bash
# Terminal 1: FastAPI backend
.venv/bin/uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000

# Terminal 2: Vite frontend
npm run dev
```

Open the local URL printed by Vite (default `http://localhost:5173`).

### Production Build (Single Server, No Dev Proxy)

Build the static React bundle into `dist/`, then let FastAPI serve both the built frontend and `/api/*` from one process:

```bash
npm run build
.venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000`.

## Build & Test Commands

- **Backend test suite**:
  ```bash
  .venv/bin/pytest -v
  ```
- **Frontend production build**:
  ```bash
  npm run build
  ```

## Handover Notes

### Replacing the Wordmark
- **Web UI**: Update the `Wordmark` component in `src/source/app.jsx` (for example, swap the placeholder `AURAA` box for an `<img>` or SVG logo) and adjust `.aa-wordmark` rules in `src/source/app.css`.
- **Client PDF**: Update the top `brand_cell` in `render_proposal_pdf` inside `backend/pdf.py` (for example, replace the `AURAA` text `Paragraph` with a ReportLab `Image` flowable).

### Editing Sample Services and Rates
- **Server catalogue (source of truth for demo packages, rates & deliverables)**: Edit `DEMO_UNIT_RATES_INR`, `SERVICES` (including `tiers`), and `SAMPLE_CLIENT_NAMES` in `backend/catalogue.py`. Unit rates are integer rupees (`unit_inr`) converted to integer paise during calculation. Because the UI loads services from `GET /api/services`, new services appear in the dropdown automatically when the backend restarts.
- **Sample button defaults**: Edit the `SAMPLE` object in `src/source/app.jsx` (and `FALLBACK_SERVICES` if the first-paint fallback list should match offline).

## Two-Minute Live Demo Script

*(Use this script for live walkthroughs; no recording is included in this repository.)*

1. **0:00 – 0:20 | Introduction & Validation**
   - Open the app (`http://127.0.0.1:8000` or `http://localhost:5173`). Point out the side-by-side layout and the disabled **Download PDF** button before any preview is generated.
   - Click **Generate preview** with blank fields to show inline field validation messages.
2. **0:20 – 0:55 | Sample Proposal (Within Budget)**
   - Click **Load sample** to populate **Demo Café**, **Social Media Management**, and **₹15,000**.
   - Click **Generate preview**. Show the **Sample proposal** badge, objective, scope, 4-week timeline, and itemized pricing (`8 × ₹1,000 = ₹8,000` + `4 × ₹1,500 = ₹6,000` = **₹14,000**), along with the green within-budget note.
3. **0:55 – 1:25 | Budget Guardrail & Stale-Preview Protection**
   - Change **Budget (INR)** from `15000` to `10000`. Highlight that the stale preview clears immediately and **Download PDF** is disabled so an outdated quote cannot be exported.
   - Click **Generate preview** again. Show that the quote remains **₹14,000** and the internal **₹4,000 over-budget** warning appears for the agency team.
4. **1:25 – 2:00 | Client-Ready A4 PDF Export**
   - Click **Download PDF** and open `auraa-proposal-demo-cafe.pdf`.
   - Confirm the **AURAA** header, **SAMPLE PROPOSAL** label, crisp rendering of **Demo Café** and **₹** symbols, itemized **₹14,000** total, and confirm that the client's budget and internal over-budget warning are omitted from the client-facing PDF.

