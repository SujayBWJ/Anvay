"""Tests for fix_report: safe fixes pass re-check, text_unchanged, idempotency, source untouched."""

from __future__ import annotations

import hashlib
from pathlib import Path

from docx import Document
from docx.shared import Cm, Pt

from report_engine import check_report, fix_report
from report_engine.tests._builders import SAMPLE_PROFILE, build_compliant_docx


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _by_rule(report: dict) -> dict[str, dict]:
    return {r["rule_id"]: r for r in report["results"]}


def test_fix_all_safe_rules_recheck_passes_and_idempotent(tmp_path: Path) -> None:
    src = build_compliant_docx(
        tmp_path / "messy.docx",
        include_toc=False,
        include_page_num=False,
    )
    doc = Document(src)
    # Break R01 (margins)
    doc.sections[0].left_margin = Cm(2.0)
    doc.sections[0].top_margin = Cm(1.5)
    # Break R02 (body font) and R03 (spacing)
    p = doc.add_paragraph()
    r = p.add_run("Wrong font and wrong spacing paragraph added to body.")
    r.font.name = "Calibri"
    r.font.size = Pt(10)
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_after = Pt(0)
    # Break R06 (real heading style size/bold)
    doc.styles["Heading 1"].font.size = Pt(13)
    doc.styles["Heading 1"].font.bold = False
    # Also break R05 (unsafe rule) to ensure it lands in skipped
    doc.add_heading("5 SKIPPED CHAPTER", level=1)
    doc.save(src)

    src_hash_before = _sha256(src)
    before = _by_rule(check_report(src, SAMPLE_PROFILE))
    for rid in ("R01", "R02", "R03", "R05", "R06", "R07", "R09"):
        assert before[rid]["status"] == "fail", f"Expected {rid} to fail before fix"

    dst = tmp_path / "fixed.docx"
    fix_res = fix_report(src, dst, SAMPLE_PROFILE)

    # Original file is never modified
    assert _sha256(src) == src_hash_before
    assert fix_res["text_unchanged"] is True

    applied_ids = {item["rule_id"] for item in fix_res["applied"]}
    assert applied_ids == {"R01", "R02", "R03", "R06", "R07", "R09"}

    skipped_ids = {item["rule_id"] for item in fix_res["skipped"]}
    assert "R05" in skipped_ids

    # Re-check: every applied safe rule must now pass
    after = _by_rule(check_report(dst, SAMPLE_PROFILE))
    for rid in applied_ids:
        assert after[rid]["status"] == "pass", f"Expected {rid} to pass after fix: {after[rid]}"

    # Idempotency: running fix_report on fixed output applies nothing
    dst2 = tmp_path / "fixed_again.docx"
    fix_res2 = fix_report(dst, dst2, SAMPLE_PROFILE)
    assert fix_res2["applied"] == []
    assert fix_res2["text_unchanged"] is True
