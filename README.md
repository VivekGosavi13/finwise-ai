![CI](https://github.com/VivekGosavi13/finwise-ai/actions/workflows/ci.yml/badge.svg)

**[Download for Windows](https://github.com/VivekGosavi13/finwise-ai/releases/latest)**: extract the zip and run `FinWise AI.exe`.

# FinWise AI — AI-powered personal finance platform

A full-stack SaaS-style application for tracking income and expenses, budgeting, saving toward goals, and getting
**data-grounded** AI insights. Built with **React + Vite + Tailwind**, **Django REST Framework**, and **PostgreSQL**.

> Every figure on screen is calculated by the backend from your own records. The AI layer never invents numbers: it can only
> rephrase facts the backend computed, and any answer containing a figure that is not in those facts is discarded.

[![CI](https://github.com/VivekGosavi13/finwise-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/VivekGosavi13/finwise-ai/actions)

**[Download for Windows](https://github.com/VivekGosavi13/finwise-ai/releases/latest)** - extract the zip, then run `FinWise AI.exe`.

![Dashboard](docs/screenshots/dashboard.png)

| Budgets | AI assistant |
|---|---|
| ![Budgets](docs/screenshots/budgets.png) | ![Assistant](docs/screenshots/assistant.png) |

![Architecture](docs/architecture/architecture.png)

## Features

| Area | What you get |
|---|---|
| **Auth & profile** | Register, JWT login/logout (refresh rotation + blacklist), forgot/reset password, change password, profile + avatar, currency, light/dark theme, JSON data backup, account deletion |
| **Dashboard** | Balance, income, expenses, savings, savings rate, cash-flow chart, category donut, recent transactions, budget usage, goals, accounts, upcoming bills, **transparent health score**; month / quarter / year / custom ranges |
| **Transactions** | Income, expense and **transfers**; search, filters (date, category, account, type), sort, pagination; edit/delete; notes; **receipt upload** (validated, served only to the owner); **CSV import with preview + duplicate detection**; CSV export; smart category suggestion |
| **Accounts** | Cash, savings, current, wallet, credit card, investment; opening balances; archive/restore; balances computed with proper double-entry style logic (transfers never change net worth) |
| **Categories** | 12 expense + 6 income defaults, custom categories with icons/colours, safe delete with re-assignment |
| **Budgets** | Overall + per-category monthly limits, progress bars, warning/exceeded states, month-over-month comparison, **recommendations from history**, copy last month |
| **Savings goals** | Contributions & withdrawals with history, progress, remaining amount, estimated completion, required monthly amount. Contributions are *allocations*, so money is never double counted as spent |
| **Recurring** | Daily/weekly/monthly/yearly, start/end dates, pause/resume, idempotent generation (DB-enforced unique occurrence), upcoming payments, month-end-safe scheduling |
| **Subscriptions** | Tracked subscription cost (monthly/yearly) + **detection of untracked recurring expenses** |
| **Reports** | Monthly and yearly reports, trends, account-wise, budget performance, net-worth trend, emergency-fund calculator; **CSV and PDF export** |
| **AI assistant** | Natural-language Q&A, data-driven insights, monthly AI summary, budget recommendations, unusual-transaction detection ("worth reviewing", never "fraud") |
| **Extras** | Notifications (budget, bills, low balance, goal reached), financial calendar, Swagger/ReDoc docs (offline assets), rate limiting |

### The AI design (and why it is trustworthy)
1. **Intent parsing** is deterministic (optionally LLM-assisted for unknown phrasing; the LLM output is schema-validated).
2. **Tools** run ORM aggregations and return facts — all money math is `Decimal` on the backend.
3. A plain-language answer is **always** rendered from the facts (this is the *fallback mode*, clearly labelled in the UI).
4. If an LLM provider is configured, it may rephrase the answer using **only** the facts JSON. A grounding validator rejects any reply with figures not present in the facts and falls back to step 3.
5. Only aggregates and category names are sent to the provider — never email, name, or transaction descriptions. The AI cannot execute transactions.

Providers (set via env, no code changes): `openai`, `groq`, `openrouter`, `ollama` (local, no key), `anthropic`, `gemini`, or `none`.

## Tech stack
React 18, Vite, Tailwind CSS, Recharts, Axios, React Router, Lucide · Django 5.2, DRF, SimpleJWT, drf-spectacular, django-filter, WhiteNoise, ReportLab · PostgreSQL 16 · Vitest + Testing Library · Django test runner.
All frontend assets are bundled locally (no CDN, system font stack) and the Swagger UI ships its own assets, so the app works offline once installed.

## Project structure
```
finwise-ai/
├── backend/            Django project (config/ + apps/{core,users,finance,budgets,savings,analytics,ai_assistant,notifications})
│   ├── tests/          74 backend tests
│   └── .env.example
├── frontend/           React app (src/{components,pages,layouts,hooks,services,context,utils,charts,test})
│   └── .env.example
├── desktop/            Electron shell + PyInstaller packaging for the Windows app
├── docs/               ARCHITECTURE.md, DATABASE.md (ER diagram + data dictionary), API.md, DEPLOYMENT.md, openapi.yaml, RESUME.md
├── docker-compose.yml  Optional Postgres (+ pgAdmin)
├── render.yaml         Render blueprint for the API
└── .github/workflows/ci.yml
```

## Quick start (local)

**Prerequisites:** Python 3.11+ (3.12 tested), Node 18+ (20/22 tested), PostgreSQL 14+ (or Docker).

### 1. Database
Option A — Docker: `docker compose up -d db`
Option B — local Postgres:
```sql
CREATE USER finwise WITH PASSWORD 'finwise' CREATEDB;   -- CREATEDB lets Django create its test database
CREATE DATABASE finwise OWNER finwise;
```
Option C — zero setup try-out: set `DATABASE_URL=sqlite:///db.sqlite3` in `backend/.env`.

### 2. Backend
```bash
cd backend
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                   # edit DJANGO_SECRET_KEY (see below) and DATABASE_URL
python manage.py migrate
python manage.py seed_demo                             # optional demo user + 6 months of sample data
python manage.py runserver                             # http://127.0.0.1:8000
```
Generate a secret key: `python -c "import secrets;print(secrets.token_urlsafe(60))"`.
Demo login (only after `seed_demo`): **demo@finwise.ai / Demo@12345**. The demo data is generated by the seed command only — real accounts start empty.

### 3. Frontend
```bash
cd frontend
npm install
npm run dev                                            # http://localhost:5173  (proxies /api to :8000)
```
Open http://localhost:5173. Password-reset emails print to the **backend console** by default.

### Enable real AI (optional)
In `backend/.env`:
```
AI_PROVIDER=openai          # or groq | openrouter | anthropic | gemini | ollama
AI_API_KEY=sk-...           # not needed for ollama
AI_MODEL=                   # blank = sensible default; verify current model names with your provider
```
Restart the server. The Assistant page badge switches from *Rule-based fallback mode* to *AI mode*.
Local/free option: install [Ollama](https://ollama.com), `ollama pull llama3.2`, set `AI_PROVIDER=ollama`.

## Testing
```bash
cd backend  && python manage.py test tests      # 74 tests (auth, isolation, balances, CSV import, recurring, budgets, goals, analytics, reports, AI)
cd frontend && npm test                          # 22 tests (PWA + auth flows, form validation, dashboard states, API error handling)
```
Backend tests also pass on SQLite: `DATABASE_URL=sqlite:///t.sqlite3 python manage.py test tests`.

## API documentation
Interactive: **http://127.0.0.1:8000/api/docs/** (Swagger) · `/api/redoc/` · raw schema `/api/schema/` · static copy `docs/openapi.yaml`
(import it into Postman: *Import → File*). Overview: [docs/API.md](docs/API.md).

## Security highlights
PBKDF2 password hashing (Django default) · JWT with rotation + blacklist · every query scoped to `request.user` and every foreign key validated against the owner · DB `CHECK`/`UNIQUE` constraints · decimal money · upload validation by extension, size **and magic bytes**, random file names, files served only via authenticated endpoints · CSV formula-injection neutralised on export · rate limits on auth, AI, import/export · no user enumeration on password reset · secrets only from environment · uniform error envelope without stack traces · production hardening (HTTPS redirect, HSTS, secure cookies) when `DJANGO_DEBUG=False`.

## Windows app & installable web app
- **Windows desktop app** (Electron + bundled backend, local SQLite, no setup for end users) - [download the latest release](https://github.com/VivekGosavi13/finwise-ai/releases/latest): see [docs/WINDOWS_APP.md](docs/WINDOWS_APP.md) — build with `desktop\build-windows.ps1`.
- **Hosted PWA** (installable from the browser on desktop and mobile): see *Installable web app* in [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md). A root `Dockerfile` offers a single-container, same-origin deployment.

## Deployment
See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) (Vercel/Netlify + Render + Neon, with **verified free-tier caveats**).

## Known limitations / future improvements
- The Windows app is distributed as an unsigned zip (SmartScreen warning: More info > Run anyway).
- Single display currency per user (no FX conversion); amounts are not converted when you change currency.
- Receipt/avatar files use local disk storage; on hosts with ephemeral disks (e.g. Render free) use S3-compatible storage (`django-storages`) or a persistent disk.
- OCR receipt scanning, bank-feed sync, loan/EMI tracker and shared (family) accounts are not implemented.
- AI-provider integrations are implemented and unit-tested with mocked HTTP; they were **not** exercised against live provider APIs (no keys available during development).
- JWTs are stored in `localStorage` (simple SPA model); for stricter XSS posture, move refresh tokens to HttpOnly cookies.
