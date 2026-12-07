# Test log

Only observed checks are recorded as results. A syntax/data check does not establish that the app works or that a gate passed. Times are in IST; exact run times were not captured.

| Time | Gate | Test/check | Result | Failure / blocker | Owner |
|---|---|---|---|---|---|
| 2026-12-07 (exact time not captured) | Data preparation | `python -B seed/verify_seed.py` | PASS — 6 subjects; 30 PDFs/resources under 300 KB; 60 questions across exactly two subjects; 52 reviewed and 8 extracted. | None reported by verifier. | Part 4 |
| 2026-12-07 (exact time not captured) | Static syntax | `python -c "from pathlib import Path; roots=[Path('fixtures'),Path('seed'),Path('tests/e2e')]; files=sorted(p for root in roots for p in root.rglob('*.py')); [compile(p.read_bytes().decode('utf-8-sig'),str(p),'exec') for p in files]; print('Syntax OK:',len(files),'Python files')"` | PASS — syntax OK for 13 Python files. | No files were written by the compile check. | Part 4 |
| 2026-12-07 (exact time not captured) | Local security scan | `rg -n -i 'sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}' docs fixtures seed tests/e2e` | PASS — no matches. | Narrow literal scan only; not a security audit. | Part 4 |
| 2026-12-07 (exact time not captured) | Documentation freeze | Inline Python stdlib audit (`python -`) | PASS — seven target documents and ten relative links checked; required sections/time marks and required Part 4 files were present; no common credential-shaped literals found; seed provenance states synthetic-only. | Narrow automated checks; this does not independently prove every fixture contains no personal data. | Part 4 |
| 2026-12-07 (exact time not captured) | E2E availability | `python -m pytest tests/e2e` | BLOCKED — no tests ran; Python reported `No module named pytest` (exit 1). | Playwright is also missing; no backend/frontend/Makefile exists. | Part 4 |

## Gate results

| Time | Gate | Test/check | Result | Failure / blocker | Owner |
|---|---|---|---|---|---|
| Pending | Gate 1 | F1/F2, 50 fixture checks, zero false passes and three clean demos | Pending — not passed | No runnable app or pytest/Playwright. | Part 4 + engine/API/UI owners |
| Pending | Gate 2 | F3/F6, permission and security tests | Pending — not passed | No app; project creation and role setup are blocked. | Part 4 + API/UI owners |
| Pending | Gate 3 | F4/F5/F7 acceptance or Roadmap badge with disabled actions | Pending — not passed | No app or feature flags; feature-specific disabled-action selectors are incomplete. | Part 4 + API/UI owners |
