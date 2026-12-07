# Decision log

Sources read for this log: ANVAY PRD + TRD v0.2, decision log (pp. 30–31); `ANVAY_CONTEXT.md` §13. The PRD records D-01–D-04 as Confirmed, D-05–D-12 as Recommended, and D-13–D-16 as Open. Context records D-17–D-23 as Recommended. No later team decision record was present in the inspected workspace.

| ID | Decision as written in source | Source status | Recorded details |
|---|---|---|---|
| D-01 | Event: campus-innovation hackathon on 7 Dec 2026, 8 hours, team of 4. | Confirmed | Source lists this as confirmed. |
| D-02 | Domain/theme: open innovation, built to help the campus. | Confirmed | Source lists this as confirmed. |
| D-03 | No feature is dropped; all seven features stay in scope. | Confirmed | Source lists this as confirmed. |
| D-04 | Tech stack is open, chosen by product needs. | Confirmed | Source lists this as confirmed. |
| D-05 | Features built in gated tiers; a missed gate means a labelled roadmap item, never a faked feature. | Recommended | No later acceptance recorded. |
| D-06 | Stack: Python/FastAPI, React/TypeScript, SQLite, local file storage. | Recommended | No later acceptance recorded. |
| D-07 | Start with one institution, one final-year-project report type, and 4–6 subjects. | Recommended | No later acceptance recorded. |
| D-08 | Roles: guest, student, guide, admin; contributor is a student. | Recommended | No later acceptance recorded. |
| D-09 | Assist-only AI: no full report generation; drafts labelled and never inserted automatically. | Recommended | No later acceptance recorded. |
| D-10 | File formats: PDF up to 15 MB and DOCX up to 10 MB. | Recommended | No later acceptance recorded. |
| D-11 | Report files deleted 30 days after last activity; user may delete at any time. | Recommended | Context §8 says retention is recommended and should be confirmed. No implementation evidence. |
| D-12 | Seed only material the team has permission to share; show provenance. | Recommended | No real-paper permission is claimed in the seed provenance record. |
| D-13 | Is pre-event code allowed by organisers? | Open in PRD; user-reported confirmation | User stated in chat that pre-event and AI-generated code is allowed. The confirming authority and organiser evidence are not identified in the workspace; record that evidence if the team requires it. |
| D-14 | Which college format/report type goes first, and who transcribes it? | Open | No decision or handbook transcription recorded. Current profile remains a placeholder. |
| D-15 | Which language-model provider, key and budget? | Open | No decision recorded. Do not put secrets in this log. |
| D-16 | Judging criteria and demo length. | Open | No decision recorded. |
| D-17 | Add `GET /api/features` so the UI can show Roadmap badges honestly. | Recommended | No later acceptance recorded. |
| D-18 | Tables are excluded from R02 and R03. | Recommended | No later acceptance recorded. |
| D-19 | Pasted comments use `source=student`; in-app guide comments use `source=guide`. | Recommended | No later acceptance recorded. |
| D-20 | 50 fixture checks are 5 reports × 10 rules; error cases are tested separately. | Recommended | No later acceptance recorded. |
| D-21 | Part 4 owns fixtures and expected results so the engine is tested against an independent oracle. | Recommended | No later acceptance recorded. |
| D-22 | Seed script creates student/guide/admin demo accounts using `DEMO_PASSWORD` from the environment. | Recommended | No later acceptance recorded; never commit the password. |
| D-23 | A guest who logs into an existing account does not merge projects; merge is out of scope. | Recommended | No later acceptance recorded. |

The source decision tables do not state a separate rationale, user-impact analysis, tier, or test change for each decision. Do not infer those fields. When the team approves or changes a decision, append a dated change record below with the owner and those details.

## Change records

| Date/time | Who | Requirement affected | Reason | User impact | Tier | Test changes | Status |
|---|---|---|---|---|---|---|---|
| — | — | — | No approved change record supplied yet. | — | — | — | Pending |
