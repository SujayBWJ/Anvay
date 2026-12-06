# ANVAY — PROJECT CONTEXT (read this first)

**How to use this document:** it is given to you together with ONE of four build prompts (`PROMPT_1_REPORT_ENGINE`, `PROMPT_2_BACKEND_API`, `PROMPT_3_FRONTEND`, `PROMPT_4_DATA_QA_DEMO`). This document explains the whole product. The prompt tells you which part is yours. Build only your part, and use this document to understand how it fits with the other three.

Source specification: ANVAY PRD + TRD v0.2 (6 Dec 2026). Where this document is more specific than the PRD, this document wins for the build; every such choice is listed in section 13.

---

## 1. Instructions to the AI assistant reading this

1. Read this whole document before writing any code.
2. Look at which build prompt came with it. That prompt names your part. Match it to section 5 and treat everything in the "Owns" column for your part as yours and nothing else.
3. Build only your part. The other three parts are being built at the same time by different people in different folders. Do not build, stub into the repo, or "helpfully" fix files that belong to another part.
4. Where your part meets another part, use the interfaces in section 7 exactly as written. Do not rename or reshape anything in them. You may add things, never rename or remove them.
5. If something you need is missing or seems wrong in another part, work around it inside your own folder, leave a `TODO(<part>)` comment, and tell the user. Never edit another part's files.
6. If the build prompt and this document disagree, the build prompt wins for your own part, and this document wins for anything shared (names, shapes, rules, enums).
7. After each build step, tell the user what works, what is stubbed or assumed, and what is still open.
8. Be honest in all copy, labels and docs. Demo data, AI drafts and unreviewed items are always labelled. A feature that is not built and tested is shown as a **Roadmap** item, never as working. Never claim approval, compliance, or tested accuracy.
9. The event is a **one-day hackathon: 7 Dec 2026, 8 hours, 4 people**. Prefer boring, working, tested code over clever code. No feature creep: if it is not in this document, do not build it.

---

## 2. The product in plain words

**ANVAY** is a campus platform for students, project guides and the department.

- **Find (study material).** Students find previous-year question papers (PYQs) and notes by branch, semester, subject and year, preview them on a phone, and download them.
- **Produce (project reports).** A student uploads a DOCX project report, picks the department's report format (a *profile*), and gets a rule-by-rule check with locations. The safe problems (margins, font, spacing, heading formatting, page numbers, table of contents) can be fixed automatically on a copy of the file. The student's text is never changed.
- **Guide feedback stops repeating.** Guide comments become a checklist. Comments that match a format rule resolve automatically only when the next upload passes that rule; content comments resolve only when ticked by a person.
- **Optional extras (Tier 3).** PYQ topic insights (every number links to its source paper and page), grounded drafting of a report section from the student's own notes, and contributing/moderating papers.

**One-line pitch:** *"Find what to study, fix what you submit, and never get the same formatting comment twice."*

**The core idea in a picture.** Today a report goes to the guide, comes back with a list of format changes, is fixed by hand, goes back, and the loop repeats for several rounds. ANVAY removes the format part of that loop: the student checks and fixes format before submitting, and the guide reviews content only.

### Personas (fictional composites from the team's own experience, not research)

| ID | Persona | Who | Uses |
|---|---|---|---|
| P1 | Meera, exam-week student | Third-year, on a phone, limited mobile data, wants the right PYQs fast | F1, F4 |
| P2 | Arjun, project-report author | Final-year, several review rounds ahead, wants to submit in the right format and never miss a comment | F2, F3, F5, F6 |
| P3 | Dr. Rao, project guide | Guides several teams, wants to review content and see progress | F3, F6 |
| P4 | Mr. Kiran, department report coordinator | Owns the report format and the paper repository | F2, F6, F7 |
| P5 | Sana, contributing senior | Wants to share papers and see them published | F7, F6 |

### A worked example (the "hero flow", used in the demo)

Arjun uploads `messy_report.docx` and picks "Final-year project report". The check returns 10 rules: some pass, some fail with locations (for example "Margins: left 2.54 cm, expected 3.5 cm", "Headings: 7 chapter titles use manual bold, not heading styles"), and one says "cannot check" because the file's style chain is unreadable. He clicks **Fix safe issues**. A *new* file comes back (his original is untouched) with a before/after list; the re-check shows margins, font, spacing, heading format, page numbers and TOC now passing. Dr. Rao's earlier comments, pasted in as a checklist, show the format items resolved automatically and the content items still open. Meera, separately, searches "DBMS 2023" on her phone and previews the paper in under 3 seconds.

---

## 3. Principles and non-goals (every part respects these)

**Principles**

1. **The student's work stays theirs.** Tools check, fix formatting, organise feedback, and draft only from supplied material. Full report generation is not offered.
2. **Deterministic first.** Format rules, search and filters are plain code. A language model is used only for comment parsing, drafting and topic suggestions, and always has a fallback.
3. **Never a false pass.** When the checker is unsure it returns `cannot_check`, never `pass`.
4. **Provenance and labels.** Every resource shows its source and review status. Demo data, AI drafts and unreviewed items are always labelled.
5. **Campus first.** Report formats and the catalogue are maintained by the department and versioned.
6. **A passing check is advisory.** It is never presented as guide approval.

**Non-goals (nobody builds these)**: exam prediction ("this question will come"); replacing the guide; plagiarism checking; an LMS (attendance, grading, live classes); hosting restricted or copyrighted material without permission and a takedown path; automatic insertion of AI text into a report; OAuth/SSO; multiple institutions; bookmarks, syllabus-coverage tracking, quizzes, revision recommendations (backlog).

---

## 4. Architecture and data flow

```
 Browser (React + TS + Vite + Tailwind, pdf.js)           PART 3 : frontend/
        |  JSON over HTTP, session cookie, /api
        v
 +----------------------------------------------------------------+
 | FastAPI backend                                PART 2 : backend/app/
 |  catalogue & search | files | auth & roles | projects |        |
 |  revisions | checklist | moderation | insights | drafting      |
 |        |                         |                 |            |
 |        | calls (Python import)   |                 +--> LLM adapter (20 s timeout,
 |        v                         v                      deterministic fallback)
 |  +-------------------+      SQLite + local file storage         |
 |  | report_engine     |      (UUID keys, storage interface)      |
 |  | PART 1            |                                          |
 |  | validate -> model |                                          |
 |  | -> R01..R10 ->    |                                          |
 |  | fixer (on a copy) |                                          |
 |  +-------------------+                                          |
 +----------------------------------------------------------------+
        ^
        |  seed/ files, fixtures/ test documents, tests/e2e, docs/  PART 4
```

**Request flows**

1. **Find:** browser → API → catalogue/resource tables → metadata returned; the PDF is streamed after a permission check.
2. **Report check:** browser uploads DOCX → API validates and stores it as a revision → `report_engine.check_report` → results stored → browser shows them. **Fix** → `report_engine.fix_report` on a copy → new revision (`source=fix`) → automatic re-check.
3. **Revision tracker:** pasted/entered comments → LLM adapter (or fallback) → checklist items saved → every new check run re-evaluates rule-linked items.

---

## 5. The four parts and who owns what

| Part | Prompt file | Builds | Owns these paths ONLY |
|---|---|---|---|
| **1. Report engine** | `PROMPT_1_REPORT_ENGINE.md` | Pure-Python library: DOCX validation, document model, rules R01–R10, fixer, profile schema, comment dictionary and item-resolution logic, CLI | `backend/report_engine/**`, `backend/requirements-engine.txt` |
| **2. Backend API** | `PROMPT_2_BACKEND_API.md` | FastAPI app, database and migrations, auth and roles, catalogue/search/files, projects/revisions/checks wiring, checklist, guide readiness, moderation, LLM adapter, PYQ insights, drafting, telemetry, seed loader, retention job | `backend/app/**`, `backend/requirements-app.txt`, `Makefile`, `.env.example` |
| **3. Frontend** | `PROMPT_3_FRONTEND.md` | All screens, mobile-first UI, pdf.js preview, mock mode, Roadmap badges | `frontend/**` |
| **4. Data, QA, demo** | `PROMPT_4_DATA_QA_DEMO.md` | Fixture DOCX files with hand-written expected results, seed data, report profile JSON, sample PDFs, end-to-end tests, traceability table, README, demo script, pitch, decision log | `fixtures/**`, `seed/**`, `tests/e2e/**`, `docs/**`, `README.md`, `DEMO_SCRIPT.md` |

If you are not sure which part you are: the prompt that came with this document starts with "PROMPT 1/2/3/4 of 4" and a title. That is your part.

**Repository layout**

```
anvay/
  backend/
    report_engine/     (Part 1)
    app/               (Part 2)
    requirements-engine.txt  requirements-app.txt
  frontend/            (Part 3)
  fixtures/            (Part 4)  test DOCX files + expected results
  seed/                (Part 4)  catalogue, resources, profile, PYQ questions, sample PDFs
  tests/e2e/           (Part 4)  Playwright
  docs/                (Part 4)  traceability, decision log, test log, pitch
  README.md  DEMO_SCRIPT.md      (Part 4)
  Makefile  .env.example         (Part 2)
```

**Pull-request rules for everyone:** touch only your own paths; one small PR per build step, titled `<engine|api|ui|data>: <step>`; rebase on main first; your own tests and lint must pass; no secrets; only the dependencies your prompt lists; no reformatting other people's files.

**Important:** the PRD lists open item D-13 (are pre-event code and AI-generated code allowed by the organisers?). **Nobody starts a build step before the team lead confirms D-13.** If code written before the event is not allowed, only Part 4 preparation work (fixtures, seed data, designs, specs) happens the evening before, and the build prompts are used at the event.

---

## 6. Shared vocabularies (identical for all parts)

- **resource.type:** `pyq`, `notes`
- **resource.exam_type:** `semester_end`, `internal`, `supplementary`
- **resource.provenance:** `admin_seeded`, `contributed`
- **resource.status:** `draft`, `pending_review`, `published`, `rejected`, `unpublished`. Public queries return only `published`.
- **role:** `student`, `guide`, `admin`. A **guest** is a user row with `status=guest` and no role. A contributor is a student.
- **user.status:** `guest`, `active`, `disabled`
- **rule_id:** `R01`..`R10` (stretch `R11` is not built unless Part 1 finishes early)
- **check status:** `pass`, `fail`, `cannot_check` (underscore everywhere in code, JSON and the database; prose may say "cannot check")
- **revision.source:** `upload`, `fix`
- **checklist item category:** `format`, `content`, `other`
- **checklist item status:** `open`, `resolved`; **resolved_by:** `rule`, `manual`, or null
- **checklist item source:** `student`, `guide`
- **report fixable flag:** rules R01, R02, R03, R06, R07, R09 are *safe* (fixable); R04, R05, R08, R10 are report-only
- **draft section keys:** profile `required_sections` names, lower-snake-cased (for example `abstract`, `introduction`)
- **error codes (DOCX validation):** `not_docx`, `legacy_doc`, `password_protected`, `corrupted`, `empty`, `too_large`, `macro_enabled`, `zip_bomb`
- **Time:** all timestamps stored and sent as UTC ISO-8601 with `Z`. The UI displays them in IST and labels them "IST (UTC+05:30)".
- **IDs:** UUID strings everywhere.

---

## 7. The interfaces between parts (fixed)

### 7.1 Report engine Python interface (Part 1 provides, Part 2 calls)

```python
# backend/report_engine/__init__.py exports exactly these:
from report_engine import (
    validate_docx, check_report, fix_report,
    load_profile, validate_profile,
    map_comment_to_rule, fallback_parse_comments, resolve_items,
    DocxError, RULE_CATALOGUE,
)

validate_docx(path) -> None                      # raises DocxError(code, message) with a code from section 6
load_profile(dict_or_path) -> Profile            # raises ValueError on an invalid profile
validate_profile(dict) -> list[str]              # list of human-readable problems, empty if valid

check_report(path, profile: dict) -> dict
# {
#   "profile_id": str, "profile_version": int,
#   "summary": {"pass": int, "fail": int, "cannot_check": int, "total": 10},
#   "warnings": [str],                           # e.g. "Document has tracked changes; checked as it currently reads."
#   "results": [
#     {"rule_id": "R01", "name": "Margins", "status": "pass|fail|cannot_check",
#      "location_ref": str|None,                 # human-readable, e.g. "Section 1; page 3, paragraph 14 'Introduction'"
#      "detail": str,                            # plain English, includes expected vs found
#      "fixable": bool}                          # True only for safe rules AND status is fail
#   ]
# }

fix_report(src_path, dst_path, profile: dict, check: dict | None = None) -> dict
# {
#   "applied": [{"rule_id": "R01", "change": str, "before": str, "after": str}],
#   "skipped": [{"rule_id": "R04", "reason": str}],
#   "text_unchanged": bool                       # engine's own self-check, see Part 1 prompt
# }
# Never modifies src_path. Writes a new DOCX to dst_path.

map_comment_to_rule(text: str) -> str | None                 # "margins too small" -> "R01"
fallback_parse_comments(raw_text: str) -> list[dict]         # [{"text", "category", "linked_rule_id"}]  one per non-empty line
resolve_items(items: list[dict], check_results: list[dict]) -> list[dict]
# items: [{"id","category","status","linked_rule_id","resolved_by"}]
# returns the items whose status should change: [{"id","status":"resolved","resolved_by":"rule"}]
# A rule-linked item resolves only if its rule's status is "pass". Content/other items never auto-resolve.
# An already-resolved rule item whose rule later fails is reopened: {"id","status":"open","resolved_by":None}.
```

**Fixed rule names:** R01 Margins, R02 Body font, R03 Spacing, R04 Heading styles, R05 Heading numbering, R06 Heading format, R07 Page numbers, R08 Required sections, R09 Table of contents, R10 Captions.

### 7.2 Report profile JSON (versioned, stored in `report_profiles.rules_json` + `sections_json`)

The values below are **placeholders**. Part 4 replaces them with the real college handbook values before the demo. Nobody hard-codes these values in code: they always come from the profile.

```json
{
  "id": "final-year-project",
  "name": "Final-year project report (placeholder values)",
  "version": 1,
  "page": { "size": "A4", "margins_cm": { "top": 2.5, "bottom": 2.5, "left": 3.5, "right": 2.5 } },
  "body": { "font": "Times New Roman", "size_pt": 12, "line_spacing": 1.5, "space_after_pt": 6 },
  "headings": {
    "numbering": "decimal",
    "levels": {
      "1": { "size_pt": 16, "bold": true, "case": "upper" },
      "2": { "size_pt": 14, "bold": true, "case": "title" },
      "3": { "size_pt": 12, "bold": true, "case": "title" }
    }
  },
  "page_numbers": { "required": true, "position": "footer_center" },
  "toc": { "required": true, "as_field": true },
  "captions": { "figure": "Figure {chapter}.{n}: {text}", "table": "Table {chapter}.{n}: {text}" },
  "required_sections": ["Certificate", "Declaration", "Acknowledgement", "Abstract",
    "Table of Contents", "List of Figures", "List of Tables", "Introduction", "References"]
}
```

The API stores this as `rules_json` (everything except `required_sections`) and `sections_json` (`required_sections`), and rebuilds the full profile dict before calling the engine. `page_numbers.position` is one of `footer_left|footer_center|footer_right|header_left|header_center|header_right`. Heading `case` is `upper`, `title`, or `sentence`.

### 7.3 Data model (Part 2 owns the tables; everyone reads the names)

| Group | Table | Key fields |
|---|---|---|
| Catalogue | `institutions` | id, name, code |
| | `programmes` | id, institution_id, name, code |
| | `schemes` | id, institution_id, name, year |
| | `subjects` | id, scheme_id, code, name |
| | `subject_offerings` | id, programme_id, semester_no, subject_id, kind (core/elective) |
| | `units` | id, subject_id, number, title |
| | `topics` | id, subject_id, unit_id, title, source_version |
| Resources | `resources` | id, subject_id, unit_id?, type, title, description, exam_session, exam_type, academic_year, source_label, provenance, status, storage_key, mime_type, size_bytes, sha256, uploader_id, reviewed_by, published_at, duplicate_of |
| | `resource_tags` | resource_id, tag |
| | `resource_flags` | id, resource_id, reporter_id, reason, status, resolved_by, resolved_at |
| | `moderation_events` | id, resource_id, actor_id, action, note, created_at |
| Users | `users` | id, display_name, email, password_hash, status, created_at |
| | `user_roles` | user_id, role |
| Report assistant | `report_profiles` | id, name, institution_id, version, rules_json, sections_json, is_active, created_by |
| | `projects` | id, owner_id, title, profile_id, profile_version, guide_id? |
| | `project_shares` | project_id, guide_id, granted_at |
| | `report_revisions` | id, project_id, number, storage_key, sha256, source, created_at |
| | `check_runs` | id, revision_id, profile_version, summary_json, created_at |
| | `check_results` | id, check_run_id, rule_id, status, location_ref, detail, fixable |
| | `fix_runs` | id, source_revision_id, output_revision_id, applied_rules_json |
| | `guide_comments` | id, project_id, author_id, raw_text, round_number, created_at |
| | `checklist_items` | id, project_id, text, category, source, status, resolved_by, linked_rule_id?, created_at |
| | `drafts` | id, project_id, section_key, input_text, output_text, model, created_at |
| PYQ insights | `pyq_questions` | id, resource_id, page_ref, question_text, marks?, topic_id, review_status (extracted/reviewed), reviewer_id |
| Telemetry | `events` | id, user_id?, name, props_json, created_at (no document content, ever) |

`report_profiles` rows are immutable: an admin "edit" inserts a new row with `version + 1` for the same logical profile and deactivates the old one. `check_runs.profile_version` records which version a run used, so old results keep their version (UC-12).

### 7.4 REST API (Part 2 provides, Part 3 calls)

Base `http://localhost:8000`, all under `/api`, JSON, UUID ids, session cookie `anvay_session` (httpOnly, SameSite=Lax), CORS allowed for `http://localhost:5173` with credentials. Lists take `limit` (default 20, max 50) and `offset`. Errors always `{"error": {"code": "...", "message": "...", "details": {}}}` with the right HTTP status. Uploads are multipart. The server never trusts client-supplied roles, MIME types or storage paths.

| Area | Endpoint | Access |
|---|---|---|
| Health | `GET /api/health` | public |
| Features | `GET /api/features` → `{"f4_insights": bool, "f5_drafting": bool, "f7_contribute": bool}` | public |
| Catalogue | `GET /api/programmes` | public |
| | `GET /api/programmes/{id}/semesters/{n}/subjects` | public |
| | `GET /api/subjects/{id}/units` | public |
| Resources | `GET /api/resources?subject_id&type&year&exam_session&q&limit&offset` | public, published only |
| | `GET /api/resources/{id}` | public if published |
| | `GET /api/resources/{id}/file?download=1` | public if published; owner/admin otherwise |
| Insights | `GET /api/subjects/{id}/insights` | public, reviewed items only |
| Auth | `POST /api/auth/guest`, `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/logout`, `GET /api/me` | mixed |
| Profiles | `GET /api/report-profiles`, `GET /api/report-profiles/{id}` | any session |
| | `POST /api/report-profiles`, `PUT /api/report-profiles/{id}` (creates a new version) | admin |
| Projects | `POST /api/projects`, `GET /api/projects`, `GET /api/projects/{id}`, `DELETE /api/projects/{id}` | owner; guide for shared (read) |
| | `POST /api/projects/{id}/share` `{guide_email}` | owner |
| Revisions | `POST /api/projects/{id}/revisions` (multipart DOCX; runs a check) | owner |
| | `GET /api/projects/{id}/revisions` | owner; guide for shared |
| | `GET /api/revisions/{id}/checks` | owner; guide for shared |
| | `POST /api/revisions/{id}/fix` → new revision + its check run + the fix report | owner |
| | `GET /api/revisions/{id}/file` | owner; guide for shared |
| Feedback | `POST /api/projects/{id}/comments` `{raw_text}` → parsed items | owner |
| | `GET /api/projects/{id}/checklist` | owner; guide for shared |
| | `PATCH /api/checklist-items/{id}` `{text?, category?, status?}` (manual tick/edit) | owner |
| | `POST /api/projects/{id}/guide-comments` `{raw_text, category?}` | guide for shared |
| | `GET /api/projects/{id}/readiness` | guide for shared; owner |
| Drafting | `POST /api/projects/{id}/drafts` `{section_key, input_text}`, `GET /api/projects/{id}/drafts` | owner |
| Contribution | `POST /api/resources` (multipart PDF + metadata) | logged-in student |
| | `GET /api/moderation/queue`, `POST /api/resources/{id}/approve`, `/reject`, `/unpublish` | admin |
| Issues | `POST /api/resources/{id}/flags` (any user); `GET /api/moderation/flags` (admin) | mixed |
| Telemetry | `POST /api/events` | any |

### 7.5 Response shapes (fixed; add fields, never rename or remove)

```
Me:            { id, display_name, email|null, status: "guest|active", roles: ["student"|"guide"|"admin"] }
Programme:     { id, name, code }
Subject:       { id, code, name, kind: "core|elective", semester_no }
Resource:      { id, subject_id, subject_name, type, title, description, exam_session, exam_type,
                 academic_year, source_label, provenance, status, size_bytes, tags: [str], published_at }
Profile:       { id, name, version, is_active, rules: <profile json minus required_sections>, required_sections: [str] }
Project:       { id, title, profile_id, profile_version, profile_name, guide: {id, display_name}|null,
                 latest_revision_number, created_at }
Revision:      { id, project_id, number, source: "upload|fix", created_at, sha256, latest_check_run_id }
CheckRun:      { id, revision_id, profile_version, created_at, summary: {pass, fail, cannot_check, total},
                 warnings: [str],
                 results: [{ rule_id, name, status, location_ref, detail, fixable }] }
FixResult:     { revision: Revision, check_run: CheckRun,
                 applied: [{rule_id, change, before, after}], skipped: [{rule_id, reason}], text_unchanged: bool }
ChecklistItem: { id, project_id, text, category, source, status, resolved_by, linked_rule_id, created_at }
Readiness:     { rule_pass_count, rule_total, open_items, revision_number, project_id }   # counts only, no content
Insights:      { subject_id, subject_name, papers_analysed, years: [int],
                 matrix: [{ topic_id, topic, year, count, marks|null,
                            sources: [{ resource_id, resource_title, page_ref, question_id }] }],
                 note: "Based on N papers; not a prediction of future exams." }
Draft:         { id, section_key, input_text, output_text, model|"fallback", label: "AI draft", created_at }
ModerationItem:{ resource: Resource, uploader_display_name, duplicate_of|null, created_at }
```

Revision upload response is a `Revision` plus its `check_run` (`{revision, check_run}`).

### 7.6 Seed data formats (Part 4 produces, Part 2's loader reads)

All under `seed/`:
- `catalogue.json`: `{institution, programmes[], schemes[], subjects[], subject_offerings[], units[], topics[]}` using the field names of section 7.3, with stable string ids.
- `resources.json`: list of `{id, subject_id, type, title, description, exam_session, exam_type, academic_year, source_label, tags[], file: "pdfs/<name>.pdf", provenance: "admin_seeded", demo: bool}`. `demo: true` means the file is a generated sample, shown with a "Demo data" label.
- `profiles/final-year-project.v1.json`: the profile of section 7.2 with real values (or placeholders plus a `_todo` list).
- `pyq_questions.json`: `[{resource_id, page_ref, question_text, marks, topic_id, review_status}]` for the two F4 subjects.
- `guide_comments_samples/*.txt`: sample pasted comments.
- `pdfs/`: the files.

### 7.7 Frontend test ids (Part 3 implements, Part 4's Playwright uses)

`branch-select`, `semester-select`, `subject-select`, `find-search-input`, `find-result-row`, `filter-year`, `filter-type`, `filter-exam-session`, `pdf-viewer`, `download-button`, `guest-banner`, `login-form`, `register-form`, `check-upload-input`, `profile-select`, `run-check-button`, `rule-row-R01` … `rule-row-R10` (each with `data-status`), `fix-button`, `before-after-list`, `download-fixed-button`, `checklist-item`, `checklist-tick`, `paste-comments-input`, `parse-comments-button`, `revision-compare`, `readiness-summary`, `share-input`, `share-button`, `queue-row`, `approve-button`, `reject-button`, `unpublish-button`, `flag-button`, `roadmap-badge`, `draft-output`, `ai-draft-label`, `insights-cell`, `error-toast`.

---

## 8. Key behaviours every part must respect

- **Never a false pass.** Unsure means `cannot_check`.
- **The original upload is never modified.** Fixes write a new revision from a copy.
- **Text is never altered** by the fixer (the only text it may add is the TOC field placeholder and page-number fields it inserts, which are listed in the change list).
- **Server-side permissions on every protected action.** A user reads or changes only their own projects, except guides on projects explicitly shared with them. Guides see counts and the checklist, not more than the share grants.
- **Uploads and document text are untrusted.** Real signature checks, size allowlists (PDF ≤ 15 MB, DOCX ≤ 10 MB), zip-bomb limits, `defusedxml`, escaped filenames, `nosniff`, no macro formats, no content in logs.
- **LLM use is minimal and safe.** Send only text the user supplied for that action. The model has no tools and no secrets. Output must be schema-valid JSON or it is discarded. 20-second timeout and a deterministic fallback. At most 20 calls per user per day. Show a notice that text is processed by an external model. Never hard-code a model name; it comes from env.
- **Everything shown is labelled.** Demo data, "AI draft", "Unreviewed", "Roadmap". Insights say "Based on N papers; not a prediction of future exams." Report checks say "Advisory — not guide approval."
- **Humans decide.** A passing check is not approval. AI drafts are never inserted into a report automatically.
- **Privacy.** Collect a display name and email only; guests hold no personal data. Report files and checklists are deleted 30 days after last activity and users can delete a project at any time (Recommended; confirm with the team).
- **Works without internet.** The demo runs locally with seeded data. Without an LLM key everything still works through fallbacks.

---

## 9. Tiers, gates and the demo-safety rule

| Tier | Features | Gate |
|---|---|---|
| 1 | **F1** Find (catalogue, search, filters, PDF preview, download) and **F2** Report Check (upload, profile, rule results, safe fixes) | Gate 1: F1 and F2 tests pass; ≥ 48 of 50 fixture rule checks correct and **zero false passes**; the core demo runs cleanly 3 times in a row |
| 2 | **F6** Accounts and roles and **F3** Revision tracker | Gate 2: F6 and F3 tests pass, including permission and security tests |
| 3 | **F4** PYQ insights, **F5** Grounded drafting, **F7** Contribute and moderate | Gate 3: each Tier 3 feature passes its own tests before it is shown |

A Tier 3 feature that misses its timebox is shown as a labelled **Roadmap** item, never as working. `GET /api/features` tells the frontend which Tier 3 features are live; the backend sets each flag to true only when that feature's tests pass.

**Schedule (targets):** tonight = preparation (decisions, fixtures, profile, repo, seed data, designs); hours 0–2 Tier 1; hours 2–5 Tier 2; hours 5–8 Tier 3 plus freeze at hour 7 and three rehearsals.

---

## 10. Definition of done (the demo)

The full demo script runs end to end without a terminal, three times in a row, on a phone-sized viewport and on desktop:

1. Pick branch and semester, search "DBMS 2023", preview the PDF on a 360 px viewport, download it.
2. Sign in as a guest, create a project, upload `02_hand_formatted.docx`, pick the profile.
3. Rule-by-rule result with locations; one rule shows `cannot_check` where appropriate.
4. Click **Fix safe issues**; download the new DOCX; the before/after list is shown; re-check shows the fixed rules passing; text is unchanged.
5. Paste guide comments; format items link to rules; upload revision 2; rule-linked items auto-resolve; content items stay open until ticked.
6. As the guide, see readiness for the shared project only; as admin, edit the profile (new version) and see old check results keep their version.
7. Tier 3: only features whose tests pass are shown as working; others carry a Roadmap badge.

---

## 11. Known limitations (be honest everywhere)

Profile values may be placeholders until transcribed from the real college handbook. The DOCX checker is heuristic for messy files and returns `cannot_check` rather than guessing. Tracked changes are checked as the document currently reads, with a warning. Tables are excluded from the body font/spacing rules (assumption). PYQ insights cover two subjects and a handful of papers, built from human-reviewed questions. Demo data is labelled. No independent accuracy testing; the 50-check fixture set is the team's own. Not an exam authority, plagiarism checker or LMS. Built for a hackathon.

---

## 12. Glossary

**PYQ:** previous-year question paper. **Profile:** the department's versioned report format (margins, fonts, headings, required sections). **Rule:** one check in the catalogue (R01–R10). **Check run:** one check of one revision. **Revision:** one uploaded or fixed DOCX. **Safe fix:** a fix the tool applies automatically on a copy. **Checklist item:** a trackable piece of feedback. **Guest:** a session without sign-up that can still own projects. **Provenance:** where a resource came from and whether it is reviewed. **Roadmap badge:** the label for a feature that is not built or did not pass its tests. **OOXML:** the XML inside a DOCX. **TOC field:** a real, updatable table-of-contents field in Word.

---

## 13. Choices this document makes beyond the PRD (log in `docs/decision-log.md`)

| ID | Choice | Status |
|---|---|---|
| D-17 | Add `GET /api/features` so the UI shows Roadmap badges honestly | Recommended |
| D-18 | Tables are excluded from R02 and R03 | Recommended |
| D-19 | Pasted comments become items with `source=student`; in-app guide comments become `source=guide` | Recommended |
| D-20 | The 50 fixture checks are 5 report fixtures × 10 rules; error-case fixtures are tested separately | Recommended |
| D-21 | Part 4 owns fixtures and expected results, so the engine is tested against an oracle it did not write | Recommended |
| D-22 | Demo accounts (student, guide, admin) are created by the seed script with a password from env `DEMO_PASSWORD` | Recommended |
| D-23 | A guest who logs into an existing account does not merge projects (out of scope) | Recommended |
