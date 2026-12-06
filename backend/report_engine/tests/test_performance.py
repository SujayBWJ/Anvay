"""Performance test: 100-page DOCX check <= 15 s, fix <= 20 s."""

from __future__ import annotations

import time
from pathlib import Path

from docx import Document
from docx.shared import Cm

from report_engine import check_report, fix_report
from report_engine.tests._builders import SAMPLE_PROFILE, build_compliant_docx


def test_100_page_report_performance(tmp_path: Path) -> None:
    # ~600 body paragraphs (~100 pages of 1.5-spaced text)
    src = build_compliant_docx(
        tmp_path / "long_100p.docx",
        include_toc=False,
        include_page_num=False,
        extra_body_paragraphs=600,
    )
    doc = Document(src)
    doc.sections[0].left_margin = Cm(2.0)
    doc.save(src)

    t0 = time.perf_counter()
    report = check_report(src, SAMPLE_PROFILE)
    check_elapsed = time.perf_counter() - t0
    assert report["summary"]["total"] == 10
    assert check_elapsed < 15.0, f"check_report took {check_elapsed:.2f}s (limit 15s)"

    dst = tmp_path / "long_100p_fixed.docx"
    t1 = time.perf_counter()
    fix_res = fix_report(src, dst, SAMPLE_PROFILE, check=report)
    fix_elapsed = time.perf_counter() - t1
    assert fix_res["text_unchanged"] is True
    assert fix_elapsed < 20.0, f"fix_report took {fix_elapsed:.2f}s (limit 20s)"
