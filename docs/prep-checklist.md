# Preparation checklist

Owners follow the PRD where it names them. “Unassigned” means no source names an owner. Statuses distinguish verified data preparation from app behavior that has not been run.

| Preparation item | Owner | Status | Evidence / next action |
|---|---|---|---|
| Confirm organisers allow pre-event and AI-generated code. | Team lead / organiser contact (name not supplied) | User-confirmed; documentary evidence pending | User stated this in chat. PRD D-13 is otherwise open; retain organiser confirmation if required by the event. |
| Collect five real anonymised reports and their guide comments. | Member C | Pending | Five synthetic fixtures exist; they do not meet the request for real anonymised reports. Use only with permission and anonymisation. |
| Transcribe and confirm the college report format in the profile. | Member C | Pending | `fixtures/profile.final-year.json` and the seed copy still contain `_placeholder: true` and `_todo`. |
| Prepare 20–30 PYQ PDFs for 4–6 subjects with permission/provenance. | Member C | Complete for synthetic substitutes; real permissions pending | 30 generated demo PDFs exist and are all synthetic. No real-paper permission is claimed. Seed verifier passed. |
| Choose two F4 subjects and hand-tag their questions. | Member C | Complete for seed data | DBMS and Operating Systems have 30 questions each. Verifier passed with 52 reviewed and 8 extracted. F4 app behavior is unverified. |
| Create repository and CI. | Team; individual owner unspecified | Partial | `.git` exists and Part 4 files exist; no CI configuration or app folders were found. |
| Set up LLM provider/key, budget and fallback. | API/LLM owner not named | Pending | No provider/budget decision or adapter implementation is present. Never record a secret here. |
| Design Find, report-results and checklist screens. | Member D (design/QA/demo) | Pending | No frontend or screen design files were found. |
| Complete README and four-minute demo script. | Member D / Part 4 | Complete as documentation; runtime validation pending | Files are written with unavailable steps marked. No live app rehearsal has occurred. |
| Record a backup demo. | Member D / Part 4 | Pending | No recording was present. |
| Run the ten-student poll and record results. | Unassigned | Pending | `docs/poll.md` still has ten empty rows. Do not claim survey findings. |
| Install E2E dependencies and run tests on the real app. | Part 4 with API/UI owners | Blocked | `pytest` and Playwright are absent; `backend/`, `frontend/` and Makefile are absent. Project creation and role setup contracts also remain open. |
| Rehearse the full demo three times on mobile and desktop. | Part 4 with API/UI owners | Blocked | Requires a runnable app, project/role contracts and successful journey tests; not run. |
