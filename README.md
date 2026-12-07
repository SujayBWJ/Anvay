# ANVAY

**Find what to study, fix what you submit, and stop repeating the same formatting comments.**

ANVAY is a campus study and project-report platform designed for students, project guides, and department teams. It brings study resources and report preparation into one place: students can find papers and notes, check a report against a department profile, and keep project revisions and guide feedback organised.

> **Repository status:** This repository contains the React frontend, the FastAPI backend, the Python report engine, synthetic seed data and test fixtures. The frontend can run against the real API or offline in mock mode.

## What ANVAY is for

- **Find study material:** search previous-year question papers and notes by programme, semester, subject, year, exam session, and type; preview PDFs and download resources.
- **Check project reports:** upload a DOCX, select a versioned report-format profile, and review rule-by-rule results. A check can pass, fail, or report that a rule cannot be checked; uncertainty is not presented as a pass.
- **Apply safe formatting fixes:** where supported, create a separate fixed revision and show what changed. The original report and its text remain untouched.
- **Keep guide feedback organised:** turn comments into a project checklist, track revisions, and resolve format-linked items only when a later check passes the linked rule.
- **Support department workflows:** maintain report profiles and review contributed resources. Optional topic insights and note-grounded drafting are planned, explicitly labelled features—not exam predictions or automatic report writing.

## What's in this repository

| Area | Current status |
| --- | --- |
| Find, search, filters, resource details, and PDF preview | Working against the API and in mock mode |
| Report check, profile guide, result states, safe-fix details, and revision comparison | Working against the API; mock checks use canned responses |
| Projects, revisions, checklist, guide sharing, and dashboard | Frontend workflows available against the API adapter/mock |
| Login and registration | API available; the screens are not implemented, so the UI starts a guest session automatically |
| Guide workspace and profile administration | Routes and product flows are specified; these screens are incomplete |
| Topic insights, drafting, contributions, and moderation | API available behind `ENABLE_F4`, `ENABLE_F5` and `ENABLE_F7` (off by default); the screens are placeholders |
| FastAPI service, report engine, database, seed/fixture data | Included under `backend/`, `seed/` and `fixtures/` |

Mock mode is for demonstrating UI flows, not for processing real documents or storing real project data. The mock service returns sample results and does not generate a downloadable fixed DOCX.

## System architecture

The system has four parts:

```text
Student / guide / department browser
        |
        | React + TypeScript frontend
        | typed API adapter (or offline mock service)
        v
FastAPI REST API
   |-- catalogue, resource files, roles, projects and revisions
   |-- check results, guide checklist, moderation and telemetry
   |-- optional insights and drafting adapters with deterministic fallbacks
   |
   +--> Python report engine: DOCX validation, rules R01–R10, safe fixes
   |
   +--> SQLite and local file storage (target/demo architecture)
```

In the intended report-check flow, the API stores each upload as a revision, calls the report engine, and saves its check results. A safe fix creates another revision and is re-checked; it never overwrites the original. Guide-facing readiness is based on counts and checklist state, not private report text.

The frontend's typed API client is in [`frontend/src/api/client.ts`](./frontend/src/api/client.ts). Its live mode targets the REST contract in [`prompts and context/ANVAY_CONTEXT.md`](./prompts%20and%20context/ANVAY_CONTEXT.md), including catalogue, profiles, projects, revisions, checks, and checklist endpoints. The API implementation is in [`backend/app`](./backend/app).

## Run the full app

### Requirements

- Python 3.11 or newer, `make`, Node.js 20 LTS or newer, and npm

### Backend

From the repository root, ideally inside a virtual environment:

```bash
pip install -r backend/requirements-app.txt -r backend/requirements-engine.txt
cp .env.example .env    # then set DEMO_PASSWORD to create the demo accounts
make seed               # creates or updates the database, then loads the demo data
make dev                # http://localhost:8000
```

`make seed` is safe to run again. With `DEMO_PASSWORD` set it also creates `student@demo.local`, `guide@demo.local` and `admin@demo.local`; until the login screen exists these can only be used through the API.

### Frontend

In a second terminal:

```bash
cd frontend
npm ci
npm run dev             # http://localhost:5173
```

The frontend uses the API at `http://localhost:8000` unless `VITE_USE_MOCK=true` is set.

## Run the frontend only (mock mode)

### Requirements

- Node.js 20 LTS or newer
- npm

### Install

```powershell
cd frontend
npm ci
```

Create `frontend/.env.local` with mock mode enabled:

```dotenv
VITE_API_BASE=http://localhost:8000
VITE_USE_MOCK=true
```

Then start the development server:

```powershell
npm run dev
```

Vite serves the frontend at `http://localhost:5173`. No backend is required in mock mode.

## Development commands

From the repository root:

```bash
make test    # API and report engine tests
make lint    # Ruff
```

From `frontend/`:

```powershell
npm run test    # Vitest and Testing Library
npm run lint    # TypeScript project check
npm run build   # TypeScript check and Vite production build
```

## Frontend structure

```text
frontend/
  src/
    api/          Typed API client, models, and error handling
    components/   Shared shell, navigation, menus, and UI
    mocks/        Offline demo fixtures and mock API
    pages/        Dashboard and project views
    screens/      Find, report check, and resource details
    test/         Test setup
  .env.example
  package.json
```

## Product principles

- **Student work stays theirs:** check and fix formatting; do not generate or insert report content.
- **Deterministic first:** format checks and search are rule-based. Optional language-model features need a clear fallback.
- **Never claim a false pass:** uncertain rules are `cannot_check` and require manual review.
- **A passing check is advisory:** it is not guide approval.
- **Show provenance and limitations:** distinguish demo data, reviewed contributions, and planned features.
- **Respect resource rights:** only share papers when permitted; contributions require review and a way to report issues.

## Project documents

- [`ANVAY PRD + TRD v0.2.pdf`](./ANVAY%20PRD%20%2B%20TRD%20v0.2.pdf) — product and technical requirements
- [`ANVAY_PRD_TRD_v0.1.docx`](./ANVAY_PRD_TRD_v0.1.docx) — earlier requirements draft
- [`ANVAY_CONTEXT.md`](./prompts%20and%20context/ANVAY_CONTEXT.md) — shared product context, target architecture, and API contract
- [`PROMPT_3_FRONTEND.md`](./prompts%20and%20context/PROMPT_3_FRONTEND.md) — frontend scope and requirements
