# ANVAY demo seed data

Everything here is synthetic. The institution and scheme are explicitly labelled demo data and do not assert real college values. The report profile is copied byte-for-byte from `fixtures/profile.final-year.json`, including `_placeholder` and `_todo`; keep those placeholders until the department handbook is transcribed and confirmed.

## Generate and verify

From the repository root run `python seed/build_seed.py` then `python seed/verify_seed.py`. The generator uses ReportLab and Python's standard library. The verifier uses only the standard library and reads uncompressed PDF page streams to check watermarks and question locations; it does not depend on pypdf or PyMuPDF. `pdf_manifest.json` records page text created by the generator.

## Contents

- One synthetic institution, CSE and ECE programmes, one demo scheme, semester 5 and 6 offerings, and six subjects with units and topics.
- Thirty PDFs: four synthetic PYQ papers and one notes PDF for each subject. Every page is labelled, and each file is under 300 KB. Search includes `DBMS 2023`.
- Sixty hand-tagged questions for exactly DBMS and Operating Systems: 30 each across four papers. `reviewed` rows are checked against the page content; some remain `extracted` for exclusion checks.
- A guarded copy of the existing profile and the three comment samples from `fixtures/`.

All resource entries have `demo: true` and `provenance: admin_seeded`. Do not present these examples as official exams or institutional policy.
