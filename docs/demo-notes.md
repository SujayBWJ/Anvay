# Demo notes and current limits

Snapshot: 2026-12-07. This records the inspected workspace and checks run during the Part 4 documentation freeze; it is not a claim that ANVAY or the full demo works.

## Verified Part 4 data/tooling

- Fixture DOCX, expected-result JSON, error fixtures and guide-comment samples are present. They are synthetic test data, not real student reports or official papers.
- The profile in fixtures and seed is still a placeholder; it has not been approved as the college format.
- `python -B seed/verify_seed.py` passed: six subjects; 30 PDF resources under 300 KB; 60 questions across exactly DBMS and Operating Systems (52 reviewed, 8 extracted).
- A Python `compile()` syntax check passed for 13 `.py` files under `fixtures/`, `seed/` and `tests/e2e/`.
- A static credential-pattern scan found no matching key-like literals in the inspected Part 4 text files. This is a narrow scan, not a security certification.

## Application and E2E status

| Area | Current evidence/status |
|---|---|
| F1 Find; F2 Report Check/Fix | Test files exist. No `backend/`, `frontend/` or `Makefile`; live behavior is unverified. |
| F3 Revision tracker; F6 Accounts/roles | Test files exist, but project creation is explicitly blocked by the missing request body/test ID. Role sessions and permissions have not run. |
| F4 Insights | A Tier 3 test checks reviewed-source links and the non-prediction note if the documented API flag is live. No API/app is available to run it. |
| F5 Drafting | Test code checks the label, supplied input and no automatic report revision, but setup depends on the blocked project fixture. |
| F7 Contribution/moderation | Blocked by missing app, real student/admin session setup, contribution metadata contract and contribution test ID. |
| Demo rehearsal | `DEMO_SCRIPT.md` now documents the intended flow, but `test_demo_script.py` can only check timing markers then skip. Three end-to-end rehearsals have not run. |
| E2E dependencies | `pytest` and Playwright are absent. A pytest command stopped with `No module named pytest`; no browser tests executed. |

Until a feature passes its gate, label it Roadmap or leave it out of the live demonstration. The E2E suite’s presence does not mean its journeys pass.

## Remaining documentation/test gaps

- The existing `docs/traceability.md` still says the E2E files are “not created.” Those files now exist, but the traceability file was outside the allowed Step 7 edit list and was left unchanged.
- `fixtures/security/README.md` describes generating zip-bomb and XML-entity payloads in tests. The inspected `tests/e2e/test_security.py` does not currently generate or exercise those payloads; this remains unverified work.
- The Step 6 `test_demo_script.py` is a blocked readiness check, not the full automated three-run playback and timing-table test required by the prompt.

## Known limitations from ANVAY_CONTEXT.md §11

- Report-profile values may remain placeholders until transcribed from the real college handbook.
- The DOCX checker is intended to be heuristic for messy files and to return `cannot_check` rather than guess. Tracked changes are checked as they currently read, with a warning.
- Tables are excluded from R02 body-font and R03 spacing checks as a documented assumption.
- Planned insights cover two subjects and a small paper set; synthetic examples do not establish insight quality.
- The 50-check fixture set is team-authored. No engine result or independent accuracy test is recorded.
- ANVAY is not an exam authority, plagiarism checker or LMS; it is a hackathon project.
- Thirty-day report/checklist deletion is recommended and needs team confirmation. No implementation was available to verify it.
- No poll results exist; do not claim survey figures.

## Demo wording

Call the PDFs synthetic demo material and the profile a placeholder. Say the 3-second preview figure is a target unless it has been measured on the real app. Never say a report is approved, a paper predicts an exam, an engine score is known, or an untested Tier 3 screen is live.
