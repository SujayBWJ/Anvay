# Traceability: use cases and features

Source: ANVAY PRD + TRD v0.2 (use cases, pp. 6-9); `ANVAY_CONTEXT.md` (feature names and interfaces); Part 4 build prompt. The supplied PRD contains the acceptance summaries below.

**How to read this table:** `manual` means a written check is documented here; it does not mean the check was executed or passed. The app and `tests/e2e/` are absent from the inspected workspace, so all checks are currently not run. The automation filenames are targets named by the prompt, not existing tests.

| ID | PRD acceptance summary | Written check / automated target | Status | Execution |
|---|---|---|---|---|
| UC-01 | Only configured branch/semester options; subjects update; choice remembered; clear empty states. | `docs/traceability.md` — MC-UC-01; target `tests/e2e/test_find.py` (not created). | manual | Not run; app absent. |
| UC-02 | Search-scoped results; subject/year/session/type filters combine; empty state offers way back; browse path at most three taps. | `docs/traceability.md` — MC-UC-02; target `tests/e2e/test_find.py` (not created). | manual | Not run; app absent. |
| UC-03 | First page visible within 3 s on 4G for files up to 15 MB; download fallback; clear errors for corrupt/missing files. | `docs/traceability.md` — MC-UC-03; target `tests/e2e/test_find.py` (not created). | manual | Not run; app absent. |
| UC-04 | For two covered subjects, topic-by-year view; every cell links to paper/page; paper count shown; not a prediction; unreviewed items excluded. | `docs/traceability.md` — MC-UC-04; target `tests/e2e/test_tier3.py` (not created). | manual | Not run; app absent. |
| UC-05 | DOCX/profile selection; each of ten rules is pass/fail/cannot-check with location; unsure is never pass; unsupported files show clear error. | `docs/traceability.md` — MC-UC-05; target `tests/e2e/test_report_check.py` (not created). | manual | Not run; app absent. |
| UC-06 | Only safe rules fixed; original untouched; new DOCX and before/after list; fixed rules pass on recheck; text unchanged. | `docs/traceability.md` — MC-UC-06; target `tests/e2e/test_fix.py` (not created). | manual | Not run; app absent. |
| UC-07 | Pasted comments become editable checklist items with category/status; nothing silently dropped; unparsed items become manual items. | `docs/traceability.md` — MC-UC-07; target `tests/e2e/test_tracker.py` (not created). | manual | Not run; app absent. |
| UC-08 | Rule-linked items resolve only after a passing recheck; content items only by manual tick; revisions 1 and 2 are comparable. | `docs/traceability.md` — MC-UC-08; target `tests/e2e/test_tracker.py` (not created). | manual | Not run; app absent. |
| UC-09 | Draft from supplied material only; missing facts are placeholders; label AI draft; no automatic insertion; no invented citations/numbers. | `docs/traceability.md` — MC-UC-09; target `tests/e2e/test_tier3.py` (not created). | manual | Not run; app absent. |
| UC-10 | Guide sees only shared reports; comments carry format/content/other category; student sees checklist items. | `docs/traceability.md` — MC-UC-10; target `tests/e2e/test_tracker.py` and `test_roles.py` (not created). | manual | Not run; app absent. |
| UC-11 | Readiness shows rule-pass count, open items, revision number and report link; unshared reports are not shown. | `docs/traceability.md` — MC-UC-11; target `tests/e2e/test_roles.py` (not created). | manual | Not run; app absent. |
| UC-12 | Admin changes parameters/sections; save makes a new profile version; earlier check results retain their version. | `docs/traceability.md` — MC-UC-12; target `tests/e2e/test_roles.py` (not created). | manual | Not run; app absent. |
| UC-13 | Only admins see moderation queue; approve/reject/edit metadata; every action logs actor and time. | `docs/traceability.md` — MC-UC-13; target `tests/e2e/test_tier3.py` (not created). | manual | Not run; app absent. |
| UC-14 | Unpublish makes file inaccessible immediately; action and reason are logged. | `docs/traceability.md` — MC-UC-14; target `tests/e2e/test_tier3.py` (not created). | manual | Not run; app absent. |
| UC-15 | Login required; file type/size validated; duplicate checksum warning; contributor sees pending/published/rejected status. | `docs/traceability.md` — MC-UC-15; target `tests/e2e/test_tier3.py` (not created). | manual | Not run; app absent. |

## Feature coverage

These are written manual checks based on the PRD feature and acceptance summaries. Their status records the coverage method only, not implementation or a passing result.

| Feature | Scope | Written check / automated target | Status | Execution |
|---|---|---|---|---|
| F1 Find | Catalogue choice, search, combined filters, empty state, PDF preview/download. | MC-F1 (UC-01–03 above); target `tests/e2e/test_find.py` (not created). | manual | Not run; app absent. |
| F2 Report Check | Profile-based ten-rule check, safe fixes, profile versions, readiness input. | MC-F2 (UC-05, UC-06, UC-11, UC-12); target `test_report_check.py`, `test_fix.py`, `test_roles.py` (not created). | manual | Not run; app absent. |
| F3 Revision tracker | Comment checklist, revision comparison/resolution, guide feedback. | MC-F3 (UC-07, UC-08, UC-10, UC-11); target `test_tracker.py`, `test_roles.py` (not created). | manual | Not run; app absent. |
| F4 PYQ insights | Topic-by-year view with source/page links, sample count, labels and reviewed-only inputs. | MC-F4 (UC-04); target `tests/e2e/test_tier3.py` (not created). | manual | Not run; app absent. |
| F5 Grounded drafting | Draft only from supplied notes, placeholders, AI label, no auto-insertion or invented citations/numbers. | MC-F5 (UC-09); target `tests/e2e/test_tier3.py` (not created). | manual | Not run; app absent. |
| F6 Accounts and roles | Guest/student/guide/admin access; sharing limits; profile versioning. | MC-F6 (UC-10–12); target `tests/e2e/test_roles.py` (not created). | manual | Not run; app absent. |
| F7 Contribute and moderate | Login, validation, duplicate warning, status, admin review and takedown logs. | MC-F7 (UC-13–15); target `tests/e2e/test_tier3.py` (not created). | manual | Not run; app absent. |

### Manual check procedure

For each `MC-UC-xx`, follow the matching PRD acceptance summary above using the corresponding UI and test data, then record observed evidence and pass/fail in `docs/test-log.md`. For `MC-F1`–`MC-F7`, execute all linked use-case checks. Do not mark a feature done merely because this written procedure exists; the relevant implementation must be present and the check must pass. Automated test function names are not specified by the prompt, and no automated tests have been created.
