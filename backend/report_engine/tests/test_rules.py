"""Unit tests for rules R01..R10 (pass, fail, and cannot_check cases) and model edge cases."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Cm, Pt
from lxml import etree

from report_engine import RULE_CATALOGUE, check_report
from report_engine.styles import W
from report_engine.tests._builders import (
    SAMPLE_PROFILE,
    add_dummy_drawing,
    build_compliant_docx,
    inject_tracked_change,
    rewrite_zip_part,
)


def _by_rule(report: dict) -> dict[str, dict]:
    return {r["rule_id"]: r for r in report["results"]}


def test_compliant_report_passes_all_ten_rules(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "compliant.docx")
    res = check_report(p, SAMPLE_PROFILE)
    assert res["summary"] == {"pass": 10, "fail": 0, "cannot_check": 0, "total": 10}
    assert [r["rule_id"] for r in res["results"]] == [c["rule_id"] for c in RULE_CATALOGUE]
    assert all(r["fixable"] is False for r in res["results"])


def test_page_number_via_complex_fldchar(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "complex_page.docx", page_num_complex=True)
    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R07"]["status"] == "pass"


def test_r01_margins_fail_and_cannot_check(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "bad_margins.docx")
    doc = Document(p)
    doc.sections[0].left_margin = Cm(2.0)
    doc.save(p)
    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R01"]["status"] == "fail"
    assert by["R01"]["fixable"] is True

    # Remove pgMar -> cannot_check
    def _drop_pgmar(raw: bytes) -> bytes:
        root = etree.fromstring(raw)
        for el in root.findall(f".//{W}pgMar"):
            el.getparent().remove(el)
        return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    rewrite_zip_part(p, "word/document.xml", _drop_pgmar)
    by2 = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by2["R01"]["status"] == "cannot_check"
    assert by2["R01"]["fixable"] is False


def test_r02_body_font_fail_and_broken_style_cannot_check(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "bad_font.docx")
    doc = Document(p)
    bad_p = doc.add_paragraph()
    run = bad_p.add_run("This paragraph uses Arial 10pt instead of Times New Roman 12pt.")
    run.font.name = "Arial"
    run.font.size = Pt(10)
    doc.save(p)

    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R02"]["status"] == "fail"
    assert by["R02"]["fixable"] is True
    assert "Arial" in by["R02"]["detail"]

    # Point a body paragraph to a non-existent style -> cannot_check
    def _break_style(raw: bytes) -> bytes:
        root = etree.fromstring(raw)
        body = root.find(f"{W}body")
        assert body is not None
        p_el = etree.SubElement(body, f"{W}p")
        ppr = etree.SubElement(p_el, f"{W}pPr")
        ps = etree.SubElement(ppr, f"{W}pStyle")
        ps.set(f"{W}val", "MissingCustomStyle999")
        r = etree.SubElement(p_el, f"{W}r")
        t = etree.SubElement(r, f"{W}t")
        t.text = "Body text inheriting from a missing style must not false-pass."
        return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    p2 = build_compliant_docx(tmp_path / "broken_chain.docx")
    rewrite_zip_part(p2, "word/document.xml", _break_style)
    by2 = _by_rule(check_report(p2, SAMPLE_PROFILE))
    assert by2["R02"]["status"] == "cannot_check"


def test_r03_spacing_fail_and_exact_cannot_check(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "bad_spacing.docx")
    doc = Document(p)
    para = doc.add_paragraph("Single spaced paragraph with wrong spacing.")
    para.paragraph_format.line_spacing = 1.0
    para.paragraph_format.space_after = Pt(0)
    doc.save(p)

    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R03"]["status"] == "fail"
    assert by["R03"]["fixable"] is True

    # Exact line spacing -> cannot_check
    p2 = build_compliant_docx(tmp_path / "exact_spacing.docx")
    doc2 = Document(p2)
    para2 = doc2.add_paragraph("Exact 18pt line spacing cannot be compared to 1.5x multiple.")
    para2.paragraph_format.line_spacing = Pt(18)
    doc2.save(p2)
    by2 = _by_rule(check_report(p2, SAMPLE_PROFILE))
    assert by2["R03"]["status"] == "cannot_check"


def test_r04_pseudo_headings_and_empty_doc(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "pseudo.docx")
    doc = Document(p)
    pseudo = doc.add_paragraph()
    run = pseudo.add_run("3. EXPERIMENTAL RESULTS")
    run.bold = True
    run.font.size = Pt(16)
    doc.save(p)

    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R04"]["status"] == "fail"
    assert by["R04"]["fixable"] is False
    assert "pseudo-heading" in by["R04"]["detail"].lower()

    # Empty doc (no headings) -> R04, R05, R06, R08 cannot_check
    empty_doc = tmp_path / "no_headings.docx"
    d = Document()
    d.add_paragraph("Just a long plain sentence with a period at the end and more than twelve words here.")
    d.save(empty_doc)
    by_empty = _by_rule(check_report(empty_doc, SAMPLE_PROFILE))
    assert by_empty["R04"]["status"] == "cannot_check"
    assert by_empty["R08"]["status"] == "cannot_check"


def test_r05_heading_numbering_gap_fails(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "gap.docx")
    doc = Document(p)
    doc.add_heading("4 CONCLUSION", level=1)  # Skipped 3
    doc.save(p)
    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R05"]["status"] == "fail"
    assert by["R05"]["fixable"] is False


def test_r06_heading_format_fail(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "bad_hformat.docx")
    doc = Document(p)
    h = doc.add_heading("3 lowercase heading", level=1)
    for r in h.runs:
        r.font.size = Pt(11)
        r.bold = False
    doc.save(p)
    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R06"]["status"] == "fail"
    assert by["R06"]["fixable"] is True


def test_r07_wrong_alignment_and_missing_page_num(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "no_pnum.docx", include_page_num=False)
    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R07"]["status"] == "fail"
    assert by["R07"]["fixable"] is True

    p2 = build_compliant_docx(
        tmp_path / "left_pnum.docx", include_page_num=True, page_num_align=WD_ALIGN_PARAGRAPH.LEFT
    )
    by2 = _by_rule(check_report(p2, SAMPLE_PROFILE))
    assert by2["R07"]["status"] == "fail"


def test_r08_missing_required_section(tmp_path: Path) -> None:
    doc = Document()
    doc.add_heading("ABSTRACT", level=1)
    doc.add_paragraph("Only an abstract here.")
    p = tmp_path / "missing_sec.docx"
    doc.save(p)
    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R08"]["status"] == "fail"
    assert "Certificate" in by["R08"]["detail"]


def test_r09_plain_text_toc_fails(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "no_toc.docx", include_toc=False)
    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R09"]["status"] == "fail"
    assert by["R09"]["fixable"] is True


def test_r10_captions_zero_items_pass_and_missing_caption_fails(tmp_path: Path) -> None:
    p_none = build_compliant_docx(tmp_path / "no_figs.docx", include_figure_and_table=False)
    by_none = _by_rule(check_report(p_none, SAMPLE_PROFILE))
    assert by_none["R10"]["status"] == "pass"
    assert "No figures or tables found" in by_none["R10"]["detail"]

    p_miss = build_compliant_docx(tmp_path / "miss_cap.docx", include_figure_and_table=False)
    doc = Document(p_miss)
    fig_p = doc.add_paragraph()
    add_dummy_drawing(fig_p)
    doc.add_paragraph("Regular body paragraph without any caption.")
    doc.save(p_miss)
    by_miss = _by_rule(check_report(p_miss, SAMPLE_PROFILE))
    assert by_miss["R10"]["status"] == "fail"


def test_tracked_changes_warning_present(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "tracked.docx")
    inject_tracked_change(p)
    res = check_report(p, SAMPLE_PROFILE)
    assert any("tracked changes" in w.lower() for w in res["warnings"])


def test_theme_font_resolution_and_tab_indent(tmp_path: Path) -> None:
    p = build_compliant_docx(tmp_path / "theme_font.docx")
    doc = Document(p)
    doc.add_paragraph("\tIndented body paragraph using a leading tab character.")
    doc.save(p)

    # Inject a theme1.xml with minorFont Times New Roman and reference minorHAnsi on Normal
    theme_xml = (
        b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        b'<a:theme xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" name="Office">'
        b'<a:themeElements><a:fontScheme name="Custom">'
        b'<a:majorFont><a:latin typeface="Times New Roman"/></a:majorFont>'
        b'<a:minorFont><a:latin typeface="Times New Roman"/></a:minorFont>'
        b'</a:fontScheme></a:themeElements></a:theme>'
    )
    rewrite_zip_part(p, "word/theme/theme1.xml", lambda _: theme_xml)

    def _use_theme_font(raw: bytes) -> bytes:
        root = etree.fromstring(raw)
        for st in root.findall(f"{W}style"):
            if st.get(f"{W}styleId") == "Normal":
                rpr = st.find(f"{W}rPr")
                if rpr is not None:
                    rf = rpr.find(f"{W}rFonts")
                    if rf is not None:
                        rf.attrib.clear()
                        rf.set(f"{W}asciiTheme", "minorHAnsi")
                        rf.set(f"{W}hAnsiTheme", "minorHAnsi")
        return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    rewrite_zip_part(p, "word/styles.xml", _use_theme_font)
    by = _by_rule(check_report(p, SAMPLE_PROFILE))
    assert by["R02"]["status"] == "pass"
