# Five-slide pitch outline

Speaker notes are prompts, not claims that the application is implemented. The personas in the project context are fictional composites, not survey respondents. The current workspace contains Part 4 data and tests but no runnable backend or frontend.

## Slide 1 — Problem

**On slide:** Students search for the right study material and repeatedly fix report formatting while guides need to focus on content.

**Speaker notes:** Explain the review loop from the PRD. The ten-student poll is empty; do not quote time saved, demand or other user-research figures.

## Slide 2 — Solution

**On slide:** ANVAY is designed to help students find study material, check and safely fix report formatting, and track feedback across revisions.

**Speaker notes:** Describe Find, Report Check and Fix, and the revision checklist as planned product capabilities. Their test files exist, but the app is absent and no E2E journeys have run successfully here.

## Slide 3 — Demo journey

**On slide:** Intended sequence: synthetic “DBMS 2023” paper; report check; safe fix on a copy; guide-comment checklist; role views; only verified Tier 3 features.

**Speaker notes:** The seed verifier passed for 30 synthetic PDFs. The browser journey has not run. Use [DEMO_SCRIPT.md](../DEMO_SCRIPT.md) as an intended walkthrough and call out blocked steps honestly.

## Slide 4 — How it works and trust

**On slide:** Target architecture: browser → API → deterministic report engine, database and file storage; optional LLM adapter with fallback. Safety rules include `cannot_check` when unsure and fixes on a copy.

**Speaker notes:** This is specified architecture and behavior, not verified runtime behavior. The five fixtures provide 50 expected rule checks; there is no engine score or independent accuracy study recorded.

## Slide 5 — Roadmap and current state

**On slide:** Tier 1: Find and Report Check. Tier 2: revision tracker and accounts/roles. Tier 3: PYQ insights, grounded drafting, contribution/moderation.

**Speaker notes:** No app files or feature flags are available in this workspace. Treat F1–F7 runtime status as unverified; show F4/F5/F7 as Roadmap unless their tests pass and disabled actions are confirmed. The current placeholder profile is not official.
