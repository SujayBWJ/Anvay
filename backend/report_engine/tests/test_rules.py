"""Unit tests for rules R01..R10 (pass, fail, and cannot_check cases) and model edge cases."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from lxml import etree

from report_engine import RULE_CATALOGUE, check_report, fix_report
from report_engine.model import build_model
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


def _add_numbering(doc: Document, level_texts: list[str], fmt: str = "decimal") -> str:
    """Add an automatic-numbering scheme and return its numId."""
    numbering = doc.part.numbering_part.element
    abstract = OxmlElement("w:abstractNum")
    abstract.set(qn("w:abstractNumId"), "900")
    for ilvl, text in enumerate(level_texts):
        lvl = OxmlElement("w:lvl")
        lvl.set(qn("w:ilvl"), str(ilvl))
        for tag, val in (("w:start", "1"), ("w:numFmt", fmt), ("w:lvlText", text)):
            el = OxmlElement(tag)
            el.set(qn("w:val"), val)
            lvl.append(el)
        abstract.append(lvl)
    numbering.append(abstract)
    num = OxmlElement("w:num")
    num.set(qn("w:numId"), "900")
    ref = OxmlElement("w:abstractNumId")
    ref.set(qn("w:val"), "900")
    num.append(ref)
    numbering.append(num)
    return "900"


def _set_num_pr(ppr: etree._Element, num_id: str, ilvl: int) -> None:
    num_pr = OxmlElement("w:numPr")
    for tag, val in (("w:ilvl", str(ilvl)), ("w:numId", num_id)):
        el = OxmlElement(tag)
        el.set(qn("w:val"), val)
        num_pr.append(el)
    ppr.append(num_pr)


def _auto_numbered_report(path: Path, headings: list[tuple[str, int]], **scheme: str) -> Path:
    doc = Document()
    num_id = _add_numbering(doc, ["%1", "%1.%2"], **scheme)
    for text, level in headings:
        heading = doc.add_heading(text, level=level)
        _set_num_pr(heading._p.get_or_add_pPr(), num_id, level - 1)
        doc.add_paragraph("Body text that follows the heading in this short sample report.")
    doc.save(path)
    return path


def test_r05_automatic_numbering(tmp_path: Path) -> None:
    good = _auto_numbered_report(
        tmp_path / "auto.docx", [("INTRODUCTION", 1), ("Scope", 2), ("DESIGN", 1), ("Layout", 2)]
    )
    labels = [p.number_label for p in build_model(good).paragraphs if p.is_real_heading]
    assert labels == ["1", "1.1", "2", "2.1"]
    assert _by_rule(check_report(good, SAMPLE_PROFILE))["R05"]["status"] == "pass"

    orphan = _auto_numbered_report(tmp_path / "orphan.docx", [("Scope", 2), ("INTRODUCTION", 1)])
    assert _by_rule(check_report(orphan, SAMPLE_PROFILE))["R05"]["status"] == "fail"

    doubled = _auto_numbered_report(tmp_path / "doubled.docx", [("CHAPTER 1: INTRODUCTION", 1)])
    assert _by_rule(check_report(doubled, SAMPLE_PROFILE))["R05"]["status"] == "fail"

    # A scheme that is not plain decimal stays unresolved instead of being guessed
    roman = _auto_numbered_report(tmp_path / "roman.docx", [("INTRODUCTION", 1)], fmt="upperRoman")
    assert _by_rule(check_report(roman, SAMPLE_PROFILE))["R05"]["status"] == "cannot_check"


def test_r05_numbering_inherited_from_heading_style(tmp_path: Path) -> None:
    doc = Document()
    num_id = _add_numbering(doc, ["%1", "%1.%2"])
    for level in (1, 2):
        _set_num_pr(doc.styles[f"Heading {level}"].element.get_or_add_pPr(), num_id, level - 1)
    for text, level in (("INTRODUCTION", 1), ("Scope", 2), ("DESIGN", 1)):
        doc.add_heading(text, level=level)
    path = tmp_path / "style_numbering.docx"
    doc.save(path)
    labels = [p.number_label for p in build_model(path).paragraphs if p.is_real_heading]
    assert labels == ["1", "1.1", "2"]
    assert _by_rule(check_report(path, SAMPLE_PROFILE))["R05"]["status"] == "pass"


def test_r05_numbers_typed_into_normal_text_fail(tmp_path: Path) -> None:
    doc = Document()
    for title in ("Chapter 1: Introduction", "Chapter 2: Design"):
        doc.add_paragraph().add_run(title).bold = True
    path = tmp_path / "typed.docx"
    doc.save(path)
    assert _by_rule(check_report(path, SAMPLE_PROFILE))["R05"]["status"] == "fail"


def test_r04_cover_page_is_not_a_fake_heading(tmp_path: Path) -> None:
    path = build_compliant_docx(tmp_path / "cover.docx")
    doc = Document(path)
    first = doc.paragraphs[0]
    first.insert_paragraph_before("My Project Report", style="Title")
    first.insert_paragraph_before().add_run("DEPARTMENT OF COMPUTER SCIENCE").bold = True
    first.insert_paragraph_before().add_run().add_break(WD_BREAK.PAGE)
    doc.save(path)
    by = _by_rule(check_report(path, SAMPLE_PROFILE))
    assert by["R04"]["status"] == "pass"
    assert by["R06"]["status"] == "pass"

    # The same bold line after the cover page is still reported
    first.insert_paragraph_before().add_run("PREFACE").bold = True
    doc.save(path)
    assert _by_rule(check_report(path, SAMPLE_PROFILE))["R04"]["status"] == "fail"


def test_r07_later_sections_inherit_the_footer(tmp_path: Path) -> None:
    path = build_compliant_docx(tmp_path / "linked.docx")
    doc = Document(path)
    doc.add_section()
    doc.save(path)
    assert _by_rule(check_report(path, SAMPLE_PROFILE))["R07"]["status"] == "pass"

    doc.sections[1].footer.is_linked_to_previous = False  # own, empty footer
    doc.save(path)
    assert _by_rule(check_report(path, SAMPLE_PROFILE))["R07"]["status"] == "fail"


def test_r07_fix_keeps_later_sections_linked(tmp_path: Path) -> None:
    path = build_compliant_docx(tmp_path / "unnumbered.docx", include_page_num=False)
    doc = Document(path)
    doc.sections[0].footer.paragraphs[0].text = "Department footer"
    doc.add_section()
    doc.save(path)
    fixed = tmp_path / "fixed.docx"
    fix_report(path, fixed, SAMPLE_PROFILE)
    assert _by_rule(check_report(fixed, SAMPLE_PROFILE))["R07"]["status"] == "pass"
    assert Document(fixed).sections[1].footer.is_linked_to_previous


def test_r10_table_ignores_a_neighbouring_figure_caption(tmp_path: Path) -> None:
    path = build_compliant_docx(tmp_path / "neighbour.docx", include_figure_and_table=False)
    doc = Document(path)
    add_dummy_drawing(doc.add_paragraph())
    doc.add_paragraph("Figure 2.1: Overview", style="Caption")
    doc.add_table(rows=1, cols=1)
    doc.add_paragraph("Table 2.1: Values", style="Caption")
    doc.save(path)
    assert _by_rule(check_report(path, SAMPLE_PROFILE))["R10"]["status"] == "pass"
