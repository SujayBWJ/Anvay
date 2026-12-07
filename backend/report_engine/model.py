"""Normalised document model built once from a validated DOCX file."""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from itertools import pairwise
from pathlib import Path
from typing import Any

from lxml import etree

from .styles import UNRESOLVED, R, StyleResolver, W, parse_theme_fonts

TWIPS_PER_CM = 566.9291338582677

MONOSPACE_FONTS = frozenset(
    {
        "courier",
        "courier new",
        "consolas",
        "lucida console",
        "monaco",
        "menlo",
        "dejavu sans mono",
        "liberation mono",
        "source code pro",
        "fira code",
        "jetbrains mono",
        "ubuntu mono",
        "roboto mono",
    }
)

_HEADING_STYLE_RE = re.compile(r"^heading\s*(\d+)$", re.IGNORECASE)
_NUMBERED_HEADING_RE = re.compile(
    r"^(?:chapter\s+\d+|(\d+(?:\.\d+)*)[.)]?\s+\S)", re.IGNORECASE
)
_CAPTION_PREFIX_RE = re.compile(r"^(?:figure|fig\.?|table)\s*\d*", re.IGNORECASE)


def _normalize_heading_title(text: str) -> str:
    cleaned = text.strip()
    cleaned = re.sub(r"^(?:chapter\s+\d+\s*[:.\-]?\s*|\d+(?:\.\d+)*[.)]?\s+)", "", cleaned, flags=re.IGNORECASE)
    return re.sub(r"\s+", " ", cleaned).strip().lower()


@dataclass
class RunInfo:
    text: str
    font_family: Any  # str | UNRESOLVED
    size_pt: Any  # float | UNRESOLVED
    bold: Any  # bool | UNRESOLVED
    italic: Any  # bool | UNRESOLVED
    caps: Any  # bool | UNRESOLVED


@dataclass
class ParagraphInfo:
    index: int
    text: str
    style_id: str | None
    style_name: str
    runs: list[RunInfo]
    font_family: Any  # dominant or UNRESOLVED
    size_pt: Any  # dominant or UNRESOLVED
    bold: Any
    italic: Any
    caps: Any
    line_spacing: Any  # float | UNRESOLVED
    line_spacing_exact: bool
    space_before_pt: Any
    space_after_pt: Any
    alignment: str | None
    indent_left_pt: float | None
    in_table: bool
    in_toc: bool
    in_header_footer: bool
    page_break_before: bool
    page_estimate: int
    section_index: int
    is_real_heading: bool = False
    real_heading_level: int | None = None
    is_pseudo_heading: bool = False
    pseudo_heading_level: int | None = None
    is_caption: bool = False
    is_code: bool = False
    is_body: bool = False
    number_label: str | None = None  # number Word displays, e.g. "1.1"
    numbering_unresolved: bool = False
    has_drawing: bool = False
    nearest_heading: str | None = None

    @property
    def numbered_text(self) -> str:
        """Text as displayed, including any automatic number."""
        text = self.text.strip()
        return f"{self.number_label} {text}" if self.number_label else text

    def location_str(self) -> str:
        snippet = self.text.strip().replace("\n", " ")[:40]
        parts = [f"Section {self.section_index + 1}", f"est. page {self.page_estimate}", f"paragraph {self.index + 1}"]
        if self.nearest_heading:
            parts.insert(1, f"under '{self.nearest_heading[:30]}'")
        if snippet:
            parts.append(f"'{snippet}'")
        return ", ".join(parts)


@dataclass
class HeaderFooterPartInfo:
    kind: str  # "header" | "footer"
    ref_type: str  # "default" | "first" | "even"
    target: str
    readable: bool
    has_page_field: bool
    page_field_alignments: list[str] = field(default_factory=list)
    text: str = ""


@dataclass
class SectionInfo:
    index: int
    page_width_cm: float | None
    page_height_cm: float | None
    margins_cm: dict[str, float] | None  # keys: top, bottom, left, right
    title_pg: bool
    headers: list[HeaderFooterPartInfo] = field(default_factory=list)
    footers: list[HeaderFooterPartInfo] = field(default_factory=list)


@dataclass
class DocElement:
    kind: str  # "paragraph" | "table" | "figure"
    index: int  # paragraph index for paragraph/figure, or sequential table index
    paragraph: ParagraphInfo | None = None
    chapter_number: int | None = None


@dataclass
class DocModel:
    paragraphs: list[ParagraphInfo]
    sections: list[SectionInfo]
    elements: list[DocElement]
    has_toc_field: bool
    toc_parse_error: bool
    has_tracked_changes: bool
    warnings: list[str]
    no_title_boundary: bool
    has_complex_numbering: bool
    table_count: int
    figure_count: int


def _extract_paragraph_runs_and_text(
    p_el: etree._Element,
    resolver: StyleResolver,
    para_rpr: dict[str, Any],
    chain_broken: bool,
) -> tuple[str, list[RunInfo], bool, bool]:
    """Extract text and runs, honoring tracked changes (accept w:ins, ignore w:del).

    Also returns (has_drawing, has_explicit_page_break).
    """
    runs: list[RunInfo] = []
    text_parts: list[str] = []
    has_drawing = False
    has_page_break = False

    def _walk_container(container: etree._Element) -> None:
        nonlocal has_drawing, has_page_break
        for child in container:
            tag = child.tag
            if tag == f"{W}del":
                # Ignore deleted tracked changes
                continue
            if tag in (f"{W}ins", f"{W}hyperlink", f"{W}smartTag", f"{W}fldSimple"):
                _walk_container(child)
                continue
            if tag == f"{W}sdt":
                sdt_content = child.find(f"{W}sdtContent")
                if sdt_content is not None:
                    _walk_container(sdt_content)
                continue
            if tag == f"{W}r":
                if child.find(f".//{W}drawing") is not None or child.find(f".//{W}pict") is not None:
                    has_drawing = True
                for br in child.findall(f"{W}br"):
                    if br.get(f"{W}type") == "page":
                        has_page_break = True
                # Skip field instruction text from visible paragraph text
                if child.find(f"{W}instrText") is not None and child.find(f"{W}t") is None:
                    continue
                r_texts: list[str] = []
                for sub in child:
                    if sub.tag == f"{W}t" and sub.text:
                        r_texts.append(sub.text)
                    elif sub.tag == f"{W}tab":
                        r_texts.append("\t")
                run_text = "".join(r_texts)
                if run_text:
                    text_parts.append(run_text)
                    props = resolver.resolve_run_props(child, para_rpr, chain_broken)
                    runs.append(
                        RunInfo(
                            text=run_text,
                            font_family=props.get("font_family", UNRESOLVED),
                            size_pt=props.get("size_pt", UNRESOLVED),
                            bold=props.get("bold", UNRESOLVED),
                            italic=props.get("italic", UNRESOLVED),
                            caps=props.get("caps", UNRESOLVED),
                        )
                    )

    _walk_container(p_el)
    return "".join(text_parts), runs, has_drawing, has_page_break


def _has_toc_in_xml(root: etree._Element) -> tuple[bool, bool]:
    """Detect a real TOC field (fldSimple, fldChar/instrText, or TOC SDT)."""
    # 1. SDT with docPartGallery == "Table of Contents"
    for gallery in root.findall(f".//{W}docPartGallery"):
        if (gallery.get(f"{W}val") or "").strip().lower() == "table of contents":
            return True, False

    # 2. w:fldSimple
    for fld in root.findall(f".//{W}fldSimple"):
        instr = (fld.get(f"{W}instr") or "").strip().upper()
        if instr.startswith("TOC"):
            return True, False

    # 3. w:fldChar begin ... w:instrText ... w:fldChar end
    in_field = False
    instr_buf: list[str] = []
    for elem in root.iter():
        if elem.tag == f"{W}fldChar":
            ftype = elem.get(f"{W}fldCharType")
            if ftype == "begin":
                in_field = True
                instr_buf = []
            elif ftype in ("separate", "end"):
                if in_field:
                    full_instr = "".join(instr_buf).strip().upper()
                    if full_instr.startswith("TOC"):
                        return True, False
                if ftype == "end":
                    in_field = False
                    instr_buf = []
        elif elem.tag == f"{W}instrText" and in_field and elem.text:
            instr_buf.append(elem.text)

    return False, False


def _inspect_header_footer_part(
    zf: zipfile.ZipFile,
    kind: str,
    ref_type: str,
    target: str,
) -> HeaderFooterPartInfo:
    norm_target = target.lstrip("/")
    if not norm_target.startswith("word/"):
        norm_target = f"word/{norm_target}"

    if norm_target not in zf.namelist():
        return HeaderFooterPartInfo(
            kind=kind,
            ref_type=ref_type,
            target=norm_target,
            readable=False,
            has_page_field=False,
        )

    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        root = etree.fromstring(zf.read(norm_target), parser=parser)
    except (etree.XMLSyntaxError, zipfile.BadZipFile, KeyError, OSError):
        return HeaderFooterPartInfo(
            kind=kind,
            ref_type=ref_type,
            target=norm_target,
            readable=False,
            has_page_field=False,
        )

    alignments: list[str] = []
    text_chunks: list[str] = []

    for p_el in root.findall(f".//{W}p"):
        p_text = "".join(t.text or "" for t in p_el.findall(f".//{W}t"))
        if p_text.strip():
            text_chunks.append(p_text.strip())

        jc = p_el.find(f"{W}pPr/{W}jc")
        align = (jc.get(f"{W}val") if jc is not None else None) or "left"
        if align in ("start",):
            align = "left"
        elif align in ("end",):
            align = "right"

        found_page_in_p = False
        for fld in p_el.findall(f".//{W}fldSimple"):
            instr = (fld.get(f"{W}instr") or "").strip().upper()
            if re.match(r"^PAGE\b", instr):
                found_page_in_p = True

        if not found_page_in_p:
            in_field = False
            buf: list[str] = []
            for elem in p_el.iter():
                if elem.tag == f"{W}fldChar":
                    ftype = elem.get(f"{W}fldCharType")
                    if ftype == "begin":
                        in_field = True
                        buf = []
                    elif ftype in ("separate", "end"):
                        if in_field:
                            instr = "".join(buf).strip().upper()
                            if re.match(r"^PAGE\b", instr):
                                found_page_in_p = True
                        if ftype == "end":
                            in_field = False
                            buf = []
                elif elem.tag == f"{W}instrText" and in_field and elem.text:
                    buf.append(elem.text)

        if found_page_in_p:
            alignments.append(align)

    return HeaderFooterPartInfo(
        kind=kind,
        ref_type=ref_type,
        target=norm_target,
        readable=True,
        has_page_field=bool(alignments),
        page_field_alignments=alignments,
        text=" ".join(text_chunks),
    )


def _parse_rels(zf: zipfile.ZipFile) -> dict[str, str]:
    rels_path = "word/_rels/document.xml.rels"
    if rels_path not in zf.namelist():
        return {}
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        root = etree.fromstring(zf.read(rels_path), parser=parser)
    except etree.XMLSyntaxError:
        return {}
    rels: dict[str, str] = {}
    for rel in root:
        rid = rel.get("Id")
        target = rel.get("Target")
        if rid and target:
            rels[rid] = target
    return rels


def _parse_section(
    sect_el: etree._Element,
    index: int,
    rels: dict[str, str],
    zf: zipfile.ZipFile,
) -> SectionInfo:
    pg_sz = sect_el.find(f"{W}pgSz")
    width_cm: float | None = None
    height_cm: float | None = None
    if pg_sz is not None:
        w_val = pg_sz.get(f"{W}w")
        h_val = pg_sz.get(f"{W}h")
        if w_val and w_val.isdigit():
            width_cm = int(w_val) / TWIPS_PER_CM
        if h_val and h_val.isdigit():
            height_cm = int(h_val) / TWIPS_PER_CM

    pg_mar = sect_el.find(f"{W}pgMar")
    margins: dict[str, float] | None = None
    if pg_mar is not None:
        parsed: dict[str, float] = {}
        ok = True
        for side in ("top", "bottom", "left", "right"):
            val = pg_mar.get(f"{W}{side}")
            if val is None:
                ok = False
                break
            try:
                parsed[side] = int(val) / TWIPS_PER_CM
            except ValueError:
                ok = False
                break
        if ok:
            margins = parsed

    title_pg = sect_el.find(f"{W}titlePg") is not None

    headers: list[HeaderFooterPartInfo] = []
    footers: list[HeaderFooterPartInfo] = []
    for href in sect_el.findall(f"{W}headerReference"):
        rid = href.get(f"{R}id")
        ref_type = href.get(f"{W}type") or "default"
        if rid and rid in rels:
            headers.append(_inspect_header_footer_part(zf, "header", ref_type, rels[rid]))
        elif rid:
            headers.append(
                HeaderFooterPartInfo(
                    kind="header", ref_type=ref_type, target="", readable=False, has_page_field=False
                )
            )
    for fref in sect_el.findall(f"{W}footerReference"):
        rid = fref.get(f"{R}id")
        ref_type = fref.get(f"{W}type") or "default"
        if rid and rid in rels:
            footers.append(_inspect_header_footer_part(zf, "footer", ref_type, rels[rid]))
        elif rid:
            footers.append(
                HeaderFooterPartInfo(
                    kind="footer", ref_type=ref_type, target="", readable=False, has_page_field=False
                )
            )

    return SectionInfo(
        index=index,
        page_width_cm=width_cm,
        page_height_cm=height_cm,
        margins_cm=margins,
        title_pg=title_pg,
        headers=headers,
        footers=footers,
    )


@dataclass
class _NumLevel:
    start: int
    fmt: str
    text: str
    has_restart: bool
    style_id: str | None


@dataclass
class _NumDef:
    abstract_id: str
    levels: dict[int, _NumLevel]
    has_override: bool


class NumberingResolver:
    """Works out the numbers Word displays for plain decimal automatic numbering.

    Only schemes such as 1 / 1.1 / 1.1.1 (optionally "Chapter 1") are resolved. Anything
    else is reported as unresolved so that callers can answer cannot_check.
    """

    def __init__(self, numbering_xml: bytes | None, resolver: StyleResolver) -> None:
        self._resolver = resolver
        self._nums: dict[str, _NumDef] = {}
        self._counters: dict[str, dict[int, int]] = {}
        if numbering_xml:
            self._parse(numbering_xml)

    def _parse(self, numbering_xml: bytes) -> None:
        parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
        try:
            root = etree.fromstring(numbering_xml, parser=parser)
        except etree.XMLSyntaxError:
            return

        def _val(parent: etree._Element, tag: str) -> str | None:
            el = parent.find(f"{W}{tag}")
            return el.get(f"{W}val") if el is not None else None

        abstracts: dict[str, dict[int, _NumLevel]] = {}
        for abs_el in root.findall(f"{W}abstractNum"):
            levels: dict[int, _NumLevel] = {}
            for lvl in abs_el.findall(f"{W}lvl"):
                ilvl = lvl.get(f"{W}ilvl") or ""
                if not ilvl.isdigit():
                    continue
                start = _val(lvl, "start") or "0"
                levels[int(ilvl)] = _NumLevel(
                    start=int(start) if start.isdigit() else 0,
                    fmt=_val(lvl, "numFmt") or "decimal",
                    text=_val(lvl, "lvlText") or "",
                    has_restart=lvl.find(f"{W}lvlRestart") is not None,
                    style_id=_val(lvl, "pStyle"),
                )
            abstracts[abs_el.get(f"{W}abstractNumId") or ""] = levels

        for num_el in root.findall(f"{W}num"):
            num_id = num_el.get(f"{W}numId")
            abstract_id = _val(num_el, "abstractNumId")
            if num_id and abstract_id is not None:
                self._nums[num_id] = _NumDef(
                    abstract_id=abstract_id,
                    levels=abstracts.get(abstract_id, {}),
                    has_override=num_el.find(f"{W}lvlOverride") is not None,
                )

    def next_label(self, p_el: etree._Element, style_id: str | None) -> tuple[str | None, bool]:
        """Advance the counters for a paragraph; return (displayed number, unresolved)."""
        num_id, ilvl = self._resolver.resolve_numbering(p_el, style_id)
        if num_id is None or num_id == "0":
            return None, False
        definition = self._nums.get(num_id)
        if definition is None or not definition.levels:
            return None, True
        if ilvl is None:
            ilvl = next(
                (i for i, lv in definition.levels.items() if style_id and lv.style_id == style_id), 0
            )
        level = definition.levels.get(ilvl)
        if level is None:
            return None, True

        counters = self._counters.setdefault(definition.abstract_id, {})
        counters[ilvl] = counters[ilvl] + 1 if ilvl in counters else level.start
        for deeper in [i for i in counters if i > ilvl]:
            del counters[deeper]

        if level.fmt in ("bullet", "none"):
            return None, False
        used = [definition.levels.get(i) for i in range(ilvl + 1)]
        if definition.has_override or any(
            lv is None or lv.fmt != "decimal" or lv.has_restart for lv in used
        ):
            return None, True
        pattern = r"\.".join(f"%{i + 1}" for i in range(ilvl + 1))
        if not re.fullmatch(rf"(?:chapter\s+)?{pattern}[.):]?\s*", level.text, re.IGNORECASE):
            return None, True

        label = level.text.strip()
        for i, lv in enumerate(used):
            # Word shows the start value for a parent level that has not appeared yet.
            label = label.replace(f"%{i + 1}", str(counters.get(i, lv.start if lv else 1)))
        return label, False


def _inherit_headers_and_footers(sections: list[SectionInfo]) -> None:
    """A section without its own header/footer reference uses the previous section's."""
    for previous, current in pairwise(sections):
        for attr in ("headers", "footers"):
            own = getattr(current, attr)
            own_types = {part.ref_type for part in own}
            own.extend(part for part in getattr(previous, attr) if part.ref_type not in own_types)


def _dominant_run_prop(runs: list[RunInfo], attr: str, fallback: Any) -> Any:
    non_ws = [r for r in runs if r.text.strip()]
    if not non_ws:
        return fallback
    values = [getattr(r, attr) for r in non_ws]
    if any(v is UNRESOLVED for v in values):
        return UNRESOLVED
    # Return the most frequent value weighted by text length
    counts: dict[Any, int] = {}
    for r, v in zip(non_ws, values, strict=False):
        counts[v] = counts.get(v, 0) + len(r.text.strip())
    return max(counts, key=lambda k: counts[k])


def _is_in_toc_sdt(p_el: etree._Element) -> bool:
    parent = p_el.getparent()
    while parent is not None:
        if parent.tag == f"{W}sdt":
            gallery = parent.find(f".//{W}docPartGallery")
            if gallery is not None and (gallery.get(f"{W}val") or "").strip().lower() == "table of contents":
                return True
        parent = parent.getparent()
    return False


def _infer_heading_level(style_id: str | None, style_name: str, ppr_props: dict[str, Any]) -> int | None:
    for candidate in (style_name, style_id or ""):
        m = _HEADING_STYLE_RE.match(candidate.strip())
        if m:
            return int(m.group(1))
    outline = ppr_props.get("outline_level")
    if isinstance(outline, int) and 1 <= outline <= 9:
        return outline
    return None


def build_model(path: str | Path, required_sections: list[str] | None = None) -> DocModel:
    """Build a normalised DocModel from a validated DOCX file."""
    file_path = Path(path)
    req_set = {s.strip().lower() for s in (required_sections or []) if s.strip()}

    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    with zipfile.ZipFile(file_path, "r") as zf:
        doc_root = etree.fromstring(zf.read("word/document.xml"), parser=parser)
        styles_xml = zf.read("word/styles.xml") if "word/styles.xml" in zf.namelist() else None
        theme_xml = (
            zf.read("word/theme/theme1.xml") if "word/theme/theme1.xml" in zf.namelist() else None
        )
        numbering_xml = (
            zf.read("word/numbering.xml") if "word/numbering.xml" in zf.namelist() else None
        )
        rels = _parse_rels(zf)

        theme = parse_theme_fonts(theme_xml)
        resolver = StyleResolver(styles_xml, theme)
        numbering = NumberingResolver(numbering_xml, resolver)

        has_tracked_changes = (
            doc_root.find(f".//{W}ins") is not None or doc_root.find(f".//{W}del") is not None
        )
        warnings: list[str] = []
        if has_tracked_changes:
            warnings.append("Document has tracked changes; it was checked as it currently reads.")

        has_toc_field, toc_parse_error = _has_toc_in_xml(doc_root)

        body = doc_root.find(f"{W}body")
        sections: list[SectionInfo] = []
        paragraphs: list[ParagraphInfo] = []
        elements: list[DocElement] = []

        if body is None:
            return DocModel(
                paragraphs=[],
                sections=[],
                elements=[],
                has_toc_field=has_toc_field,
                toc_parse_error=toc_parse_error,
                has_tracked_changes=has_tracked_changes,
                warnings=warnings,
                no_title_boundary=True,
                has_complex_numbering=False,
                table_count=0,
                figure_count=0,
            )

        # Collect all sectPr in document order
        sect_els: list[etree._Element] = []
        for p_el in body.findall(f".//{W}p"):
            sp = p_el.find(f"{W}pPr/{W}sectPr")
            if sp is not None:
                sect_els.append(sp)
        body_sect = body.find(f"{W}sectPr")
        if body_sect is not None:
            sect_els.append(body_sect)

        for idx, sp in enumerate(sect_els):
            sections.append(_parse_section(sp, idx, rels, zf))
        _inherit_headers_and_footers(sections)

    # Walk body children to preserve paragraph/table/figure order
    para_idx = 0
    table_count = 0
    figure_count = 0
    page_est = 1
    current_section = 0
    in_toc_field_stream = False

    def _process_paragraph(p_el: etree._Element, in_table: bool, in_toc_sdt: bool) -> ParagraphInfo:
        nonlocal para_idx, page_est, current_section, in_toc_field_stream, figure_count

        # Track multi-paragraph TOC field state
        is_toc_para = in_toc_sdt or in_toc_field_stream
        for elem in p_el.iter():
            if elem.tag == f"{W}instrText" and elem.text and elem.text.strip().upper().startswith("TOC"):
                in_toc_field_stream = True
                is_toc_para = True
            elif (
                elem.tag == f"{W}fldChar"
                and elem.get(f"{W}fldCharType") == "end"
                and in_toc_field_stream
            ):
                in_toc_field_stream = False

        style_id, style_name, ppr_props, para_rpr, chain_broken = resolver.resolve_paragraph_props(p_el)
        if style_name.lower().startswith("toc") or (style_id and style_id.lower().startswith("toc")):
            is_toc_para = True

        if ppr_props.get("page_break_before"):
            page_est += 1

        text, runs, has_drawing, has_page_break = _extract_paragraph_runs_and_text(
            p_el, resolver, para_rpr, chain_broken
        )

        number_label, numbering_unresolved = numbering.next_label(p_el, style_id)

        real_level = _infer_heading_level(style_id, style_name, ppr_props)
        is_real_heading = real_level is not None and bool(text.strip()) and not in_table and not is_toc_para

        dom_font = _dominant_run_prop(runs, "font_family", para_rpr.get("font_family", UNRESOLVED))
        dom_size = _dominant_run_prop(runs, "size_pt", para_rpr.get("size_pt", UNRESOLVED))
        dom_bold = _dominant_run_prop(runs, "bold", para_rpr.get("bold", False))
        dom_italic = _dominant_run_prop(runs, "italic", para_rpr.get("italic", False))
        dom_caps = _dominant_run_prop(runs, "caps", para_rpr.get("caps", False))

        is_caption = (
            style_name.lower() == "caption"
            or (style_id or "").lower() == "caption"
            or bool(_CAPTION_PREFIX_RE.match(text.strip()))
        )

        is_code = (
            "code" in style_name.lower()
            or (isinstance(dom_font, str) and dom_font.strip().lower() in MONOSPACE_FONTS)
        )

        info = ParagraphInfo(
            index=para_idx,
            text=text,
            style_id=style_id,
            style_name=style_name,
            runs=runs,
            font_family=dom_font,
            size_pt=dom_size,
            bold=dom_bold,
            italic=dom_italic,
            caps=dom_caps,
            line_spacing=ppr_props.get("line_spacing", UNRESOLVED),
            line_spacing_exact=bool(ppr_props.get("line_spacing_exact", False)),
            space_before_pt=ppr_props.get("space_before_pt", 0.0),
            space_after_pt=ppr_props.get("space_after_pt", UNRESOLVED),
            alignment=ppr_props.get("alignment"),
            indent_left_pt=ppr_props.get("indent_left_pt"),
            in_table=in_table,
            in_toc=is_toc_para,
            in_header_footer=False,
            page_break_before=bool(ppr_props.get("page_break_before", False)),
            page_estimate=page_est,
            section_index=current_section,
            is_real_heading=is_real_heading,
            real_heading_level=real_level if is_real_heading else None,
            is_caption=is_caption,
            is_code=is_code,
            number_label=number_label,
            numbering_unresolved=numbering_unresolved,
            has_drawing=has_drawing,
        )
        para_idx += 1
        paragraphs.append(info)

        if not in_table:
            elements.append(DocElement(kind="paragraph", index=info.index, paragraph=info))
            if has_drawing:
                figure_count += 1
                elements.append(DocElement(kind="figure", index=info.index, paragraph=info))

        if has_page_break:
            page_est += 1
        if p_el.find(f"{W}pPr/{W}sectPr") is not None:
            current_section += 1
            page_est += 1

        return info

    def _walk_body(container: etree._Element, in_toc_sdt: bool = False) -> None:
        nonlocal table_count
        for child in container:
            if child.tag == f"{W}p":
                _process_paragraph(child, in_table=False, in_toc_sdt=in_toc_sdt)
            elif child.tag == f"{W}tbl":
                table_count += 1
                elements.append(DocElement(kind="table", index=table_count - 1))
                for p_el in child.findall(f".//{W}p"):
                    _process_paragraph(p_el, in_table=True, in_toc_sdt=in_toc_sdt)
            elif child.tag == f"{W}sdt":
                gallery = child.find(f".//{W}docPartGallery")
                child_toc = in_toc_sdt or (
                    gallery is not None
                    and (gallery.get(f"{W}val") or "").strip().lower() == "table of contents"
                )
                sdt_content = child.find(f"{W}sdtContent")
                if sdt_content is not None:
                    _walk_body(sdt_content, in_toc_sdt=child_toc)

    _walk_body(body)

    # Estimate typical body font size from non-heading paragraphs for pseudo-heading heuristic
    body_sizes = [
        p.size_pt
        for p in paragraphs
        if p.text.strip()
        and not p.in_table
        and not p.in_toc
        and not p.is_real_heading
        and isinstance(p.size_pt, (int, float))
        and len(p.text.split()) > 12
    ]
    typical_body_size = (
        sorted(body_sizes)[len(body_sizes) // 2] if body_sizes else 12.0
    )

    # Second pass: classify pseudo-headings
    for p in paragraphs:
        stripped = p.text.strip()
        if (
            not stripped
            or p.in_table
            or p.in_toc
            or p.is_real_heading
            or p.is_caption
            or p.is_code
            or p.style_name.lower() in ("title", "subtitle")
        ):
            continue
        words = stripped.split()
        if len(words) > 12 or stripped.endswith("."):
            continue

        norm_title = _normalize_heading_title(stripped)
        matches_req = norm_title in req_set
        num_match = _NUMBERED_HEADING_RE.match(stripped)
        all_bold = bool(p.runs) and all(r.bold is True for r in p.runs if r.text.strip())
        has_alpha = any(c.isalpha() for c in stripped)
        is_all_caps = has_alpha and (stripped == stripped.upper() or p.caps is True)
        is_larger = isinstance(p.size_pt, (int, float)) and p.size_pt > typical_body_size + 0.5
        align_ok = p.alignment in (None, "left", "start", "center")

        if matches_req or num_match or ((all_bold or is_all_caps or is_larger) and align_ok):
            p.is_pseudo_heading = True
            # Infer pseudo-heading level
            if num_match and num_match.group(1):
                depth = len(num_match.group(1).split("."))
                p.pseudo_heading_level = min(depth, 3)
            elif re.match(r"^chapter\s+\d+", stripped, re.IGNORECASE) or matches_req or is_larger or is_all_caps:
                p.pseudo_heading_level = 1
            else:
                p.pseudo_heading_level = 2

    # Third pass: determine title-page boundary, nearest heading, front-matter lists, and body text
    first_boundary_idx: int | None = None
    for p in paragraphs:
        if p.is_real_heading or p.is_pseudo_heading:
            norm = _normalize_heading_title(p.text)
            is_chapter = bool(re.match(r"^(?:chapter\s+\d+|1[.)]?\s+)", p.text.strip(), re.IGNORECASE))
            if norm in req_set or is_chapter or p.is_real_heading:
                first_boundary_idx = p.index
                break

    no_title_boundary = first_boundary_idx is None

    # Large or bold lines on the cover page (title, names, college) are not section headings
    if first_boundary_idx is not None:
        for p in paragraphs:
            if (
                p.index < first_boundary_idx
                and p.page_estimate == 1
                and p.is_pseudo_heading
                and not _NUMBERED_HEADING_RE.match(p.text.strip())
            ):
                p.is_pseudo_heading = False
                p.pseudo_heading_level = None

    nearest: str | None = None
    in_front_matter_list = False
    for p in paragraphs:
        if p.is_real_heading or p.is_pseudo_heading:
            nearest = p.text.strip()
            norm = _normalize_heading_title(p.text)
            in_front_matter_list = norm in ("list of figures", "list of tables")
        p.nearest_heading = nearest

        before_boundary = first_boundary_idx is not None and p.index < first_boundary_idx
        p.is_body = (
            bool(p.text.strip())
            and not p.is_real_heading
            and not p.is_pseudo_heading
            and not p.is_caption
            and not p.in_table
            and not p.in_toc
            and not p.in_header_footer
            and not p.is_code
            and not in_front_matter_list
            and not before_boundary
        )

    # Attach chapter_number to elements for R10
    cur_ch: int | None = None
    for el in elements:
        if el.kind == "paragraph" and el.paragraph is not None:
            p = el.paragraph
            if p.is_real_heading or p.is_pseudo_heading:
                m_ch = re.match(r"^(?:chapter\s+(\d+)|(\d+)(?:\.\d+)*[.)]?\s+)", p.numbered_text, re.IGNORECASE)
                if m_ch:
                    ch_str = m_ch.group(1) or m_ch.group(2)
                    if ch_str and ch_str.isdigit():
                        cur_ch = int(ch_str)
        el.chapter_number = cur_ch

    has_complex_numbering = any(
        (p.is_real_heading or p.is_pseudo_heading) and p.numbering_unresolved
        for p in paragraphs
    )

    return DocModel(
        paragraphs=paragraphs,
        sections=sections,
        elements=elements,
        has_toc_field=has_toc_field,
        toc_parse_error=toc_parse_error,
        has_tracked_changes=has_tracked_changes,
        warnings=warnings,
        no_title_boundary=no_title_boundary,
        has_complex_numbering=has_complex_numbering,
        table_count=table_count,
        figure_count=figure_count,
    )
