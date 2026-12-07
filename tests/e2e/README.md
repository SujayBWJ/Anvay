# Part 4 Tier 1 E2E tests

These tests use the real ANVAY web app and API. They do not create mock application code. Every journey is parameterized for desktop (1280×800) and mobile (360×740). A missing API or empty seed stops the pytest session with a non-zero `BLOCKED` result (exit code 5); it is not reported as a pass or a collection of silent skips.

## Install Python dependencies

From the repository root:

```powershell
python -m pip install -r fixtures/requirements.txt
python -m playwright install chromium
```

The allowed dependency list in `fixtures/requirements.txt` includes pytest and Playwright. `--slow` increases browser action/navigation timeouts from 30 to 60 seconds; it does not relax the strict 3-second PDF first-page target.

## Start ANVAY

Use the commands specified by the Part 4 prompt/context, in separate terminals where a service must keep running:

1. Create the database and load the seed data from the repository root: `make seed`.
2. Start the backend: `make dev`.
3. Start the frontend: `cd frontend`, then `npm install`, then `npm run dev`.

The context specifies the API at `http://localhost:8000` and frontend at `http://localhost:5173`. Override these with `--api-url` / `--base-url` or `ANVAY_API_URL` / `ANVAY_BASE_URL` if the team runs them elsewhere.

## One-command Tier 1 run

From the repository root:

```powershell
python -m pytest -o log_cli=true --log-cli-level=INFO tests/e2e/test_find.py tests/e2e/test_report_check.py tests/e2e/test_fix.py
```

Add `--slow` after `pytest` for longer browser action timeouts. The Find test logs elapsed PDF preview time and the strict 3.000-second target.

## What is covered

- `test_find.py`: CSE semester 5 DBMS search, combined year/type/session filters, empty results, PDF.js canvas preview timing, download, and the documented resource flag endpoint.
- `test_report_check.py`: guest session, hand-written `02_hand_formatted.expected.json` statuses for R01–R10, `cannot_check` handling, and the documented error codes for legacy, corrupted and oversized files.
- `test_fix.py`: safe-fix results, before/after list, unchanged-text message, fixed DOCX hash, recheck statuses and unchanged original revision hash.

## Contract blockers to resolve with teammates

The inspected workspace has no `backend/`, `frontend/`, `Makefile` or `tests/e2e/` before this harness. In addition, context §7.7 does not provide a project-create test ID, and §7.4 lists `POST /api/projects` without its request body. The shared `project_id` fixture therefore fails explicitly with a Part 2/Part 3 TODO instead of guessing. Report-check and fix journeys cannot run until that contract is supplied.

Section 7.7 also has no dedicated empty-state or preview-open test ID. The Find test uses the standard `status` role for a non-empty empty-state message and currently assumes clicking the result row opens the PDF viewer; this assumption is marked in the test for confirmation with Part 3. Controls named `*-select` are checked to be native selects; if the frontend uses custom controls, update the interaction helper from the real UI contract rather than adding guessed selectors.

Failure screenshots are saved under `tests/e2e/artifacts/`. Do not interpret the current blocked state as an E2E pass; these journeys must run against the real application.
