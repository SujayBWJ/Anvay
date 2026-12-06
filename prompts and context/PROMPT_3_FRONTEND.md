# PROMPT 3 of 4 — Frontend (frontend/)

Paste everything below into your coding tool, together with `ANVAY_CONTEXT.md`.

---

You are building ONE part of a hackathon product called **ANVAY**, a campus platform where students find study material and prepare project reports. Three teammates are building the other parts at the same time in separate folders. Your part is **everything the judges see**: the web app. It must be mobile-first (a student on a phone before exams) and also excellent on a laptop.

Product in one line: *find what to study, fix what you submit, and never get the same formatting comment twice.*

Problem wording to use in the UI and copy: students find papers and notes through scattered chats and drives; a project report goes to the guide, comes back with a long list of format changes, and the loop repeats for several rounds; guides write the same formatting comments for every student. ANVAY puts one searchable catalogue and one format checker in front of students and keeps guides focused on content.

## 0. Pull-request rules (follow exactly so your PRs are always accepted)

- You own ONLY `frontend/**`. Do not create or edit any other file.
- Do not touch `backend/**`, `Makefile`, `.env.example` (teammates 1 and 2), or `fixtures/**`, `seed/**`, `tests/e2e/**`, `docs/**`, `README.md`, `DEMO_SCRIPT.md` (teammate 4).
- Keep PRs small: one per build step, titled `ui: <step name>`. Rebase on main before opening each PR.
- `npm run build`, `npm run lint` and `npm run test` (Vitest) inside `frontend/` must pass before every PR.
- No secrets. Allowed dependencies: `react`, `react-dom`, `react-router-dom`, `@tanstack/react-query`, `tailwindcss`, `lucide-react`, `pdfjs-dist`, `date-fns`, `date-fns-tz`, `vitest`, `@testing-library/react`, `@testing-library/user-event`, `msw`, `openapi-typescript` (dev only, optional).
- The backend is built by teammates at the same time. **You must be able to run the whole app without it.** Build a mock mode (section 3) and switch to the real API by changing one env var.

## 1. Stack
React + Vite + TypeScript + Tailwind, in `frontend/`. API base from `VITE_API_BASE` (default `http://localhost:8000`). Mock mode with `VITE_USE_MOCK=true`. Dev server on port **5173**. All requests use `credentials: "include"` (the session is an httpOnly cookie). Strict TypeScript, no `any` in the API client.

## 2. The API you will call (fixed)

Endpoints, shapes, enums and test ids are in `ANVAY_CONTEXT.md` sections 6, 7.4, 7.5 and 7.7. Build a typed client from them in `src/api/` (one function per endpoint, one error type `ApiError {status, code, message, details}` parsed from `{"error": {...}}`).

Rules for time: all timestamps arrive as UTC ISO strings. Always display in IST and label it ("IST"), using `date-fns-tz` with `Asia/Kolkata`.

Feature flags: call `GET /api/features` once at startup. For each Tier 3 feature (`f4_insights`, `f5_drafting`, `f7_contribute`) that is `false`, still show its menu entry and screen entry point but render a **RoadmapBadge** ("Roadmap — not available in this demo", `data-testid="roadmap-badge"`) and a short description, and disable the actions. Never render a Tier 3 feature as working when its flag is false, and never fake its data.

## 3. Mock mode (build this first)
- Fixtures in `frontend/src/mocks/`, served with MSW (or an in-memory client) when `VITE_USE_MOCK=true`.
- Include: a catalogue (1 institution, 2 programmes, 4–6 subjects per semester for at least semester 5); about 30 published resources (PYQ and notes, mixed years 2021–2024, a few with `provenance: "contributed"`, a few tagged `demo-data`); one report profile ("Final-year project report", with placeholder values, labelled so); a project with two revisions and two check runs; check results covering all three statuses (`pass`, `fail`, `cannot_check`) with realistic locations and details; a checklist mixing format items (linked to rules) and content items; a guide user with one shared project and readiness counts; a moderation queue with 3 items and 2 flags; an insights matrix for two subjects with sources; sample AI drafts.
- Mock the behaviours so the **whole demo works offline**: guest session, register (guest upgrade keeps projects), login with roles (student/guide/admin demo users), upload a DOCX (any file is accepted in mock mode; return the canned check run; the second upload returns a better run so auto-resolution is visible), fix (returns a fixed revision, a before/after list and `text_unchanged: true`), paste comments (parse by splitting lines and keyword-matching rules), tick items, share with guide, approve/reject/unpublish, flag, draft generation (placeholders and the AI label), profile edit (creates version + 1).
- A switch in the mock settings makes `features` return all true or Tier 3 off, so both demo paths can be rehearsed.

## 4. Screens (mobile-first, 360 px upward)

### Student area
1. **Home / Find (`/`)** — the first thing Meera sees. A branch select and semester select (remembered in `localStorage`, defaulting to the last choice), a subject select that updates with the choice, a large search box (`find-search-input`), and filter chips for subject, year, exam session and type. Results as cards or rows (`find-result-row`) with title, year, type, subject, a **Demo data** or **Contributed — reviewed** badge from provenance, and size. Clear empty state ("No papers match. Clear filters or browse by subject.") with a back-to-browse action. From home to an opened paper is at most three taps via the browse path. Skeleton loaders; error toast with the server's `message`.
2. **Resource detail (`/resources/:id`)** — metadata, provenance and review status, a `pdf-viewer` built on `pdfjs-dist` that renders the first page quickly and lazy-loads later pages (use range requests, show a spinner then the page), page zoom, a `download-button`, a "Report an issue" button (`flag-button`) opening a reason modal. If the PDF fails to load: a clear message and a download fallback link. Must be usable one-handed on 360 px.
3. **Insights (`/subjects/:id/insights`)** — Tier 3 (F4). When live: a topic-by-year matrix; each cell (`insights-cell`) is a link to the paper at that page (`/resources/:id?page=N`), shows count (and marks if present), and the screen always shows "Based on N papers; not a prediction of future exams." Never show unreviewed data. When the flag is off: RoadmapBadge.
4. **Report Check (`/check`)** — upload a DOCX (`check-upload-input`; drag and drop on desktop, file picker on mobile), choose a profile (`profile-select`; shows name and version), `run-check-button`. Guests can do this without signing up; show a persistent, dismissible **guest banner** (`guest-banner`) offering sign-up to keep their work. Results: a summary bar (pass / fail / cannot check counts), then ten rule rows (`rule-row-R01`…`rule-row-R10`, each with `data-status`): rule name, status chip with **text and an icon** (never colour alone), location, plain-English detail with expected vs found, and a "Safe fix available" tag where `fixable`. `cannot_check` rows say why in plain words and never look like a pass. A permanent note: "A passing check is advisory, not guide approval."
5. **Fix and compare** — `fix-button` ("Fix safe issues") produces a new revision. Show a `before-after-list` (one row per applied change: rule, what changed, before → after), the list of skipped rules with reasons ("Needs a manual change"), a line "Your text was not changed" shown only when `text_unchanged` is true (if false, show an error and do not offer the download), and `download-fixed-button`. A `revision-compare` view shows two check runs side by side with per-rule status movement (fail → pass, etc.). The original revision is always shown as untouched and downloadable.
6. **Projects (`/projects`, `/projects/:id`)** — list and detail: title, profile and version, revisions with their summaries, a checklist panel (see 7), share-with-guide (`share-input`, `share-button`, generic error "No guide found with that email"), delete project with confirmation, and a retention notice "Report files are deleted 30 days after last activity."
7. **Checklist / Revision tracker** — inside the project page. Paste guide comments (`paste-comments-input`, `parse-comments-button`); items appear with category chips (format/content/other), source, status and, when linked, the rule id with its latest status. Items are editable. Tick (`checklist-tick`) to resolve manually. After a re-upload, items that resolved by rule show "Resolved by check (R03 passes)"; content items never auto-resolve and say so in a tooltip. Show a notice "Comments are processed by an external language model when configured" next to the parse button, hidden when the health endpoint says the model is not configured. Nothing is silently dropped: the count of pasted lines must equal the count of created items shown in a small summary.
8. **Drafts (`/projects/:id/drafts`)** — Tier 3 (F5). Pick a section from the profile's required sections, paste notes, generate. Output panel (`draft-output`) always carries an **AI draft** label (`ai-draft-label`), shows `[student to supply: …]` placeholders highlighted, has Copy and Export-as-text buttons, and **never offers to insert into the report**. Calls remaining today are shown if the API provides them. Flag off: RoadmapBadge.
9. **Contribute (`/contribute`)** — Tier 3 (F7). Login required; upload PDF with required metadata and a rights confirmation checkbox; duplicate warning; status list of the user's uploads (pending/published/rejected). Flag off: RoadmapBadge.
10. **Sign up / Log in** — `register-form`, `login-form`, college email hint when the backend rejects the domain, password rules inline.

### Guide area
11. **Shared projects (`/guide`)** — list of projects shared with the guide; each opens a read-only view with `readiness-summary` (rule pass count, open items, revision number — counts only), a link to the revision file download, the checklist (read-only ticks hidden), and an "Add guide comment" form (category chips: format/content/other) that creates items for the student. Shows nothing for unshared projects.

### Admin area
12. **Profiles (`/admin/profiles`)** — list versions; edit rule parameters (margins, body font/size/spacing, heading levels, page number position, TOC required, captions patterns) and the ordered required-sections list with add/remove/reorder; Save creates a new version and the screen says so ("Saved as version 3. Earlier check results keep the version they used."). Server validation problems shown inline. Show a banner when values are labelled placeholders.
13. **Moderation (`/admin/moderation`)** — Tier 3 (F7). Queue (`queue-row`) with approve (`approve-button`), reject (reason required), edit metadata, and **unpublish** (`unpublish-button`, reason required); flags list; audit trail per resource. Flag off: RoadmapBadge.

## 5. Design requirements
- Calm, professional, light theme. Mobile: a bottom tab bar (Find, Check, Projects, Account); desktop: a left sidebar. Top bar shows "ANVAY" and a small **Demo mode** tag when the data is demo data.
- Status chips: pass green, fail red, cannot check amber/grey; each with an icon and text. Provenance badges: Demo data (grey), Contributed – reviewed (blue), Unreviewed (amber).
- Every computed number or flag has a tooltip or a one-line explanation (what "cannot check" means, why a rule is safe to fix, what "resolved by check" means).
- Empty states, loading skeletons, and friendly error toasts (`error-toast`) that show the server's `message`. Never show raw stack traces or JSON.
- Responsive: designed at 360 px first, good at 768 px and 1280 px. Tap targets ≥ 44 px. Avoid horizontal scrolling. Light on data: lazy-load the PDF viewer chunk, no large images.
- **Accessibility:** semantic HTML, keyboard navigation everywhere, visible focus rings, contrast ≥ 4.5:1, labelled inputs, accessible error messages (`role="alert"`), modals trap focus and close on Escape, tables have headers, status never conveyed by colour alone.
- Language: say "paper", "report", "rule", "checklist", "format". No jargon. Never say "approved" for a passing check; say "meets the format rules".
- Don't render user-supplied text as HTML. Escape everything.

## 6. Tests (Vitest + Testing Library; run in mock mode)
- IST formatting helper (UTC to IST boundaries, midnight rollover).
- Rule row rendering for all three statuses (text present, `data-status` correct, `cannot_check` never styled as pass).
- Fix flow in mock mode: before/after list shown; download hidden when `text_unchanged` is false.
- Checklist: pasting N lines creates N items; rule-linked item shows resolved-by-rule after the second mock upload; content item stays open.
- RoadmapBadge shown for each Tier 3 feature when its flag is off, and the action buttons are disabled.
- Guest banner appears for guests, hides after registration; role-based navigation (guide and admin routes hidden from students).
- Search: filters combine; empty state appears; remembered branch/semester loaded from `localStorage`.
- Insights cell links include the resource id and page.
- Draft output always shows the AI label.

## 7. Build order (one PR each)
1. `ui: scaffold, routing, layout, API client, mock mode, feature flags, test ids`
2. `ui: find (home, search, filters, resource detail, pdf viewer)` (F1) — Tier 1
3. `ui: report check (upload, profile, results, fix, before/after, revision compare)` (F2) — Tier 1 → **Gate 1**
4. `ui: auth (guest banner, register, login), projects, share, guide area` (F6)
5. `ui: checklist and revision tracker` (F3) → **Gate 2**
6. `ui: admin profiles` (F6 admin)
7. `ui: insights, drafts, contribute, moderation` — Tier 3, one PR each, each behind its flag
8. `ui: polish (empty states, tooltips, accessibility, performance)`
9. `ui: switch to real API` — set `VITE_USE_MOCK=false`, fix any shape differences on the frontend side only, and report any backend mismatches to me instead of editing backend files.

After each step, tell me what works, what is stubbed, and any assumption you made.
