# ANVAY four-minute demo walkthrough

**Status: intended walkthrough, not a report that the app is working.** The source prompt defines this four-minute flow. In the inspected workspace there is no backend, frontend, Makefile, or runnable `DEMO_SCRIPT.md` runner; pytest and Playwright are also absent. Do not present any step as live unless the relevant app feature has been run successfully and met its gate. If a step is unavailable, say so and use the fallback below.

The intended live order is mobile first, then desktop. Keep all seeded resources labelled **Synthetic demo material**.

## 0:00 — Find a study paper

**Intended action:** Open the phone-sized view. Choose CSE and semester 5, search “DBMS 2023,” preview the synthetic paper and download it. The first-page preview has a strict 3-second target in the source prompt.

**Say:** “This is generated demo material, not an official university paper.” Mention the “three taps”/three-second claim only if the live UI and timing have been verified. In this workspace, the Find test is authored but has not run against an app.

## 0:50 — Check a report as a guest

**Intended action:** Start a guest session, create a project, select the final-year profile and upload `fixtures/reports/02_hand_formatted.docx`. Show the ten rule rows against `02_hand_formatted.expected.json`, including its hand-written `cannot_check` case.

**Say:** “The profile still contains placeholders; it is not confirmed as the department’s official format.” Do not claim these results appeared in a live app here. Project creation is blocked because its request body and UI test ID are not specified, and the app is absent.

## 1:40 — Apply safe fixes, only if verified

**Intended action:** If the real application and Fix journey pass, click **Fix safe issues**, show the before/after list, download the new DOCX and recheck it. Compare the original revision/hash to confirm it remains unchanged.

**Say:** “Only the documented safe formatting rules are candidates for automatic fixes. The original should remain untouched and text should remain unchanged.” If the feature is unavailable or has not passed its checks, skip the action and say that it is not verified.

## 2:30 — Show feedback tracking, only if verified

**Intended action:** If the tracker passes, paste the guide’s comments from `fixtures/guide_comments/comments_01.txt`, show linked format items, upload the next revision and show rule-linked items resolving only after a passing recheck. Keep the content comment open until a person ticks it. The pasted-comment source is `student`; in-app guide comments use `guide` according to the context.

**Say:** “Content feedback still needs a person’s decision.” The tracker test exists but cannot run here because project creation and the application are unavailable.

## 3:10 — Guide and department views, only if verified

**Intended action:** If Gate 2 passes, show a guide only the readiness counts/checklist for a project explicitly shared with them. Then, if the admin profile-version test passes, show a new profile version and confirm an older check still records its original version.

**Say:** “A format check is advisory, not guide approval.” If the role sessions or permissions are not verified, do not switch into an invented role or claim the page is access-controlled. Role setup is blocked in the inspected workspace.

## 3:40 — Tier 3 status and close

**Intended action:** Read `GET /api/features` in a working build. Show F4 insights only when every number links to reviewed source papers/pages and the non-prediction note is present; show F5 only when drafts are labelled “AI draft,” use supplied notes and are not inserted automatically; show F7 only when contribution, moderation and audit behavior pass. Otherwise show the relevant Roadmap badge and disabled actions.

**Current workspace status:** no live feature flags or app UI can be checked. F4, F5 and F7 are therefore **unverified and must be treated as Roadmap**, not working. If the Roadmap UI is also unavailable, say they are planned and do not imply a screen exists.

**Close:** “ANVAY is designed to help students find study material, fix report formatting safely, and keep content review with people.”

## Pre-demo checklist

- [ ] Start and verify the real backend, frontend and seed loader; the specified commands remain pending verification in this workspace.
- [ ] Confirm the placeholder report profile with the department before describing it as official.
- [x] Confirm the seed data is synthetic and run the seed verifier; it reports 30 labelled PDFs under 300 KB.
- [ ] Confirm student, guide and admin demo accounts from the backend owner; set `DEMO_PASSWORD` locally and never commit it.
- [ ] Keep the report and error fixtures ready; explain that they are synthetic test documents.
- [ ] Verify each feature and its gate before showing it as live.
- [ ] Prepare two browser windows only after role/session behavior is confirmed.
- [ ] Record a backup demo; none is present in the inspected workspace.
- [ ] Rehearse the whole walkthrough three times on mobile and desktop and record real timings; this has not been done.

## If something breaks

1. If the frontend owner confirms mock mode is implemented, try the specified `VITE_USE_MOCK=true` configuration and label the result as mock data. Mock mode is not available to verify here.
2. Otherwise play a recorded backup only if the team has made and checked one; no recording was found in this workspace.
3. If neither is ready, stop the live flow, explain which parts are planned or blocked, and do not simulate successful actions.

## Likely judge questions

**“Is this just ChatGPT?”** The design uses deterministic rules for report checks and search. An optional model is specified only for comment parsing, drafting and topic suggestions, with a fallback. The application is absent here, so runtime behavior is unverified.

**“Will it write the report for students?”** No. Full report generation is a non-goal. A future draft is limited to supplied material, labelled, and never inserted automatically.

**“Is the format correct for our college?”** Not confirmed. The current profile contains placeholders; the department must transcribe and approve the handbook values.

**“How accurate is it?”** The fixtures contain 50 expected rule checks. No engine score or independent accuracy test is recorded, so do not claim a measured accuracy result or zero false passes.

**“Are these real papers?”** No. The 30 seed PDFs are synthetic demo materials. No real-paper permission is claimed. The project specifies provenance and flag/takedown workflows, but those app workflows have not been verified.

**“What about privacy?”** The product requirements call for minimal account data, no document contents in logs, an external-model notice and 30-day file/checklist deletion. The application is unavailable, and the retention recommendation still needs team confirmation.

**“How is this better than asking the guide?”** The goal is to catch repeatable format problems before guide review so the guide can focus on content. This is a product goal, not a measured user outcome; the poll is still empty.
