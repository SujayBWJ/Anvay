# Demo gates

A gate passes only when every acceptance criterion has evidence recorded in `docs/test-log.md`. Written tests, syntax checks, seed verification and partial runs are not gate passes.

## Common setup (commands specified by the project prompt; pending verification)

Use separate terminals for the services that must keep running. These commands cannot currently run because `backend/`, `frontend/` and `Makefile` are absent:

1. From the repository root, load the application seed: `python -m app.seed`.
2. Start the backend: `make dev` (specified backend port: 8000).
3. From `frontend/`, install and start the frontend: `npm install`, then `npm run dev` (specified frontend port: 5173).
4. Install E2E dependencies: `python -m pip install -r fixtures/requirements.txt`, then `python -m playwright install chromium`.
5. Once the real app and dependencies are ready, run all E2E files: `python -m pytest -o log_cli=true --log-cli-level=INFO tests/e2e`.

The local seed-data verifier that did run is `python -B seed/verify_seed.py`; that verifies Part 4 data only.

## Gate 1 — Tier 1: F1 Find and F2 Report Check/Fix

- [ ] Run `python -m pytest tests/e2e/test_find.py tests/e2e/test_report_check.py tests/e2e/test_fix.py` against the real app on desktop and mobile.
- [ ] Score the five report fixtures × ten rules: at least **48/50 correct**.
- [ ] Record **zero false passes** (expected status is not `pass`, actual status is `pass`).
- [ ] Confirm empty-state, PDF first-page preview, download, error handling, safe fix and unchanged original.
- [ ] The PDF preview target is 3 seconds; record actual timings. Do not report the target as an observed result.
- [ ] Run the full core demo three times cleanly on both 360×740 and 1280×800. The supplied prompt expects the demo test to fail on the first error and record a timing table.
- [ ] Record the fixture-score runner and results. The source defines the 50-check threshold but does not provide a runnable score command in this workspace.

**Gate 1 status: NOT PASSED.** No application tests or fixture-score run were executed.

## Gate 2 — Tier 2: F3 Revision tracker and F6 Accounts/Roles

- [ ] Run `python -m pytest tests/e2e/test_tracker.py tests/e2e/test_roles.py tests/e2e/test_security.py` against the real app on desktop and mobile.
- [ ] Verify comment parsing, revision history, rule-linked resolution and content comments remaining open until a person ticks them.
- [ ] Verify server-side permissions: student access boundaries, shared-project guide access, admin-only actions and not-found for another user’s project URL.
- [ ] Run the required security checks and log actual responses; do not count explicit skips/blocks as passes.

**Gate 2 status: NOT PASSED.** The app is absent; the project-creation and role-session contracts are incomplete.

## Gate 3 — Tier 3: F4 Insights, F5 Grounded Drafting, F7 Contribute/Moderate

- [ ] Run `python -m pytest tests/e2e/test_tier3.py` against the real app on desktop and mobile.
- [ ] Read documented `GET /api/features` booleans.
- [ ] For each feature, either pass its acceptance criteria or confirm its Roadmap badge and that its actions are disabled. A flag alone or badge alone is insufficient.
- [ ] F4: every displayed number/cell has reviewed source paper and page links, paper count is shown, and the “not a prediction” note is present.
- [ ] F5: draft uses supplied notes, is labelled “AI draft,” and is not inserted into a report automatically.
- [ ] F7: contribution/moderation permissions and audit behavior pass before it is shown live.
- [ ] Record actual output; do not treat skipped/blocked checks as passing.

**Gate 3 status: NOT PASSED.** No app or feature-flag response is available. The current `test_demo_script.py` check is not a full playback.

## Current workspace result

The seed verifier and Python syntax check passed. `python -m pytest tests/e2e` stopped before collection with `No module named pytest`; Playwright and the application files are also absent. These are preparation checks, not gate evidence. All three gates remain not passed.
