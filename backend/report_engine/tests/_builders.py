"""In-test DOCX builders for report_engine unit, fixer, and performance tests."""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt
from lxml import etree

SAMPLE_PROFILE: dict[str, Any] = {
    "id": "final-year-project",
    "name": "Final-year project report (test fixture profile)",
    "version": 1,
    "page": {
        "size": "A4",
        "margins_cm": {"top": 2.5, "bottom": 2.5, "left": 3.5, "right": 2.5},
    },
    "body": {
        "font": "Times New Roman",
        "size_pt": 12,
        "line_spacing": 1.5,
        "space_after_pt": 6,
    },
    "headings": {
        "numbering": "decimal",
        "levels": {
            "1": {"size_pt": 16, "bold": True, "case": "upper"},
            "2": {"size_pt": 14, "bold": True, "case": "title"},
            "3": {"size_pt": 12, "bold": True, "case": "title"},
        },
    },
    "page_numbers": {"required": True, "position": "footer_center"},
    "toc": {"required": True, "as_field": True},
    "captions": {
        "figure": "Figure {chapter}.{n}: {text}",
        "table": "Table {chapter}.{n}: {text}",
    },
    "required_sections": [
        "Certificate",
        "Declaration",
        "Acknowledgement",
        "Abstract",
        "Table of Contents",
        "List of Figures",
        "List of Tables",
        "Introduction",
        "References",
    ],
}


def add_page_field_simple(paragraph: Any) -> None:
    fld = OxmlElement("w:fldSimple")
    fld.set(qn("w:instr"), " PAGE ")
    r = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "1"
    r.append(t)
    fld.append(r)
    paragraph._p.append(fld)


def add_page_field_complex(paragraph: Any) -> None:
    for ftype, instr_text in (("begin", None), (None, " PAGE "), ("separate", None), ("end", None)):
        r = OxmlElement("w:r")
        if ftype:
            fc = OxmlElement("w:fldChar")
            fc.set(qn("w:fldCharType"), ftype)
            r.append(fc)
        else:
            it = OxmlElement("w:instrText")
            it.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
            it.text = instr_text
            r.append(it)
        paragraph._p.append(r)


def add_toc_field(paragraph: Any) -> None:
    r1 = OxmlElement("w:r")
    fc1 = OxmlElement("w:fldChar")
    fc1.set(qn("w:fldCharType"), "begin")
    r1.append(fc1)
    paragraph._p.append(r1)

    r2 = OxmlElement("w:r")
    it = OxmlElement("w:instrText")
    it.set("{http://www.w3.org/XML/1998/namespace}space", "preserve")
    it.text = ' TOC \\o "1-3" \\h \\z \\u '
    r2.append(it)
    paragraph._p.append(r2)

    r3 = OxmlElement("w:r")
    fc3 = OxmlElement("w:fldChar")
    fc3.set(qn("w:fldCharType"), "separate")
    r3.append(fc3)
    paragraph._p.append(r3)

    r4 = OxmlElement("w:r")
    t = OxmlElement("w:t")
    t.text = "Table of contents entries"
    r4.append(t)
    paragraph._p.append(r4)

    r5 = OxmlElement("w:r")
    fc5 = OxmlElement("w:fldChar")
    fc5.set(qn("w:fldCharType"), "end")
    r5.append(fc5)
    paragraph._p.append(r5)


def add_dummy_drawing(paragraph: Any) -> None:
    r = OxmlElement("w:r")
    drawing = OxmlElement("w:drawing")
    r.append(drawing)
    paragraph._p.append(r)


def build_compliant_docx(
    path: Path,
    *,
    profile: dict[str, Any] = SAMPLE_PROFILE,
    include_toc: bool = True,
    include_page_num: bool = True,
    page_num_complex: bool = False,
    page_num_align: WD_ALIGN_PARAGRAPH = WD_ALIGN_PARAGRAPH.CENTER,
    include_figure_and_table: bool = True,
    extra_body_paragraphs: int = 0,
) -> Path:
    """Build a DOCX that passes all 10 rules against `profile`."""
    doc = Document()

    sec = doc.sections[0]
    sec.page_width = Cm(21.0)
    sec.page_height = Cm(29.7)
    sec.top_margin = Cm(profile["page"]["margins_cm"]["top"])
    sec.bottom_margin = Cm(profile["page"]["margins_cm"]["bottom"])
    sec.left_margin = Cm(profile["page"]["margins_cm"]["left"])
    sec.right_margin = Cm(profile["page"]["margins_cm"]["right"])

    normal = doc.styles["Normal"]
    normal.font.name = profile["body"]["font"]
    normal.font.size = Pt(profile["body"]["size_pt"])
    normal.paragraph_format.line_spacing = profile["body"]["line_spacing"]
    normal.paragraph_format.space_after = Pt(profile["body"]["space_after_pt"])

    for lvl_str, cfg in profile["headings"]["levels"].items():
        h_style = doc.styles[f"Heading {lvl_str}"]
        h_style.font.name = profile["body"]["font"]
        h_style.font.size = Pt(cfg["size_pt"])
        h_style.font.bold = cfg["bold"]

    if include_page_num:
        footer = sec.footer
        fp = footer.paragraphs[0]
        fp.alignment = page_num_align
        if page_num_complex:
            add_page_field_complex(fp)
        else:
            add_page_field_simple(fp)

    # Required front-matter sections (Heading 1 uppercase)
    for sec_name in ("Certificate", "Declaration", "Acknowledgement", "Abstract"):
        doc.add_heading(sec_name.upper(), level=1)
        doc.add_paragraph(
            f"This is the {sec_name.lower()} body text written clearly for the final-year project report."
        )

    doc.add_heading("TABLE OF CONTENTS", level=1)
    if include_toc:
        toc_p = doc.add_paragraph()
        add_toc_field(toc_p)

    doc.add_heading("LIST OF FIGURES", level=1)
    doc.add_paragraph("Figure 1.1: System Architecture .... 5")

    doc.add_heading("LIST OF TABLES", level=1)
    doc.add_paragraph("Table 1.1: Performance Summary .... 6")

    doc.add_heading("1 INTRODUCTION", level=1)
    doc.add_paragraph(
        "The project addresses academic resource discovery and report formatting compliance for campus students."
    )
    doc.add_heading("1.1 Problem Statement", level=2)
    doc.add_paragraph(
        "Students lose hours fixing margins, fonts, and headings manually across multiple guide review rounds."
    )
    doc.add_heading("1.2 Objectives and Scope", level=2)
    doc.add_paragraph(
        "Our objective is to provide deterministic checks and safe automatic fixes without altering student prose."
    )

    if include_figure_and_table:
        fig_p = doc.add_paragraph()
        add_dummy_drawing(fig_p)
        doc.add_paragraph("Figure 1.1: System Architecture", style="Caption")

        doc.add_paragraph("Table 1.1: Performance Summary", style="Caption")
        tbl = doc.add_table(rows=2, cols=2)
        tbl.cell(0, 0).text = "Metric"
        tbl.cell(0, 1).text = "Value"
        tbl.cell(1, 0).text = "Latency"
        tbl.cell(1, 1).text = "120 ms"

    doc.add_heading("2 METHODOLOGY", level=1)
    doc.add_paragraph(
        "The system parses OOXML styles directly and evaluates ten deterministic formatting rules."
    )
    doc.add_heading("2.1 Rule Evaluation Pipeline", level=2)
    doc.add_paragraph(
        "Each rule inspects the normalised document model and reports pass, fail, or cannot_check."
    )

    for i in range(extra_body_paragraphs):
        doc.add_paragraph(
            f"Paragraph {i + 1}: Additional detailed project narrative explaining design choices, "
            "evaluation methodology, and observed behaviour across campus test cases."
        )

    doc.add_heading("REFERENCES", level=1)
    doc.add_paragraph("[1] Campus Project Report Handbook, 2026.")

    doc.save(path)
    return path


def rewrite_zip_part(docx_path: Path, part_name: str, transform: Any) -> None:
    """Apply `transform(bytes) -> bytes` to a single ZIP entry inside a DOCX file."""
    with zipfile.ZipFile(docx_path, "r") as zin:
        items = [(info, zin.read(info.filename)) for info in zin.infolist()]
    with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zout:
        found = False
        for info, data in items:
            if info.filename == part_name:
                data = transform(data)
                found = True
            zout.writestr(info, data)
        if not found:
            zout.writestr(part_name, transform(b""))


def remove_zip_part(docx_path: Path, part_name: str) -> None:
    with zipfile.ZipFile(docx_path, "r") as zin:
        items = [(info, zin.read(info.filename)) for info in zin.infolist() if info.filename != part_name]
    with zipfile.ZipFile(docx_path, "w", zipfile.ZIP_DEFLATED) as zout:
        for info, data in items:
            zout.writestr(info, data)


def inject_tracked_change(docx_path: Path) -> None:
    """Wrap a paragraph run with w:ins and add a w:del sibling."""
    w_ns = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    w = f"{{{w_ns}}}"

    def _edit(raw: bytes) -> bytes:
        root = etree.fromstring(raw)
        body = root.find(f"{w}body")
        assert body is not None
        p = body.find(f"{w}p")
        assert p is not None
        ins = etree.SubElement(p, f"{w}ins")
        ins.set(f"{w}id", "1")
        ins.set(f"{w}author", "Guide")
        r_ins = etree.SubElement(ins, f"{w}r")
        t_ins = etree.SubElement(r_ins, f"{w}t")
        t_ins.text = " (inserted)"

        dele = etree.SubElement(p, f"{w}del")
        dele.set(f"{w}id", "2")
        dele.set(f"{w}author", "Guide")
        r_del = etree.SubElement(dele, f"{w}r")
        dt = etree.SubElement(r_del, f"{w}delText")
        dt.text = "deleted text"
        return etree.tostring(root, xml_declaration=True, encoding="UTF-8", standalone=True)

    rewrite_zip_part(docx_path, "word/document.xml", _edit)
