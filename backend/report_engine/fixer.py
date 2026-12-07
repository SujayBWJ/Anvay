"""Safe, idempotent OOXML report fixer that operates on a copy without altering text."""

from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from typing import Any

from lxml import etree

from .catalogue import SAFE_RULE_IDS
from .checker import check_report
from .model import TWIPS_PER_CM, DocModel, _normalize_heading_title, build_model
from .profile import Profile, load_profile
from .styles import R, W
from .validate import validate_docx

TOC_PLACEHOLDER_TEXT = "Right-click and choose Update Field to build the table of contents."

_REL_NS = "http://schemas.openxmlformats.org/package/2006/relationships"
_CT_NS = "http://schemas.openxmlformats.org/package/2006/content-types"
_FOOTER_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer"
_HEADER_REL_TYPE = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/header"
_FOOTER_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"
_HEADER_CT = "application/vnd.openxmlformats-officedocument.wordprocessingml.header+xml"
_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def _xml_parser() -> etree.XMLParser:
    return etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)


def _get_or_create(parent: etree._Element, tag: str, insert_first: bool = False) -> etree._Element:
    el = parent.find(tag)
    if el is None:
        el = etree.Element(tag)
        if insert_first:
            parent.insert(0, el)
        else:
            parent.append(el)
    return el


def _paragraph_texts_from_doc_xml(doc_root: etree._Element, ignore_toc_placeholder: bool = False) -> list[str]:
    """Extract ordered paragraph texts (accepting w:ins, ignoring w:del and instrText)."""
    texts: list[str] = []
    body = doc_root.find(f"{W}body")
    if body is None:
        return texts

    for p_el in body.findall(f".//{W}p"):
        chunks: list[str] = []

        def _walk(node: etree._Element, out: list[str]) -> None:
            for child in node:
                if child.tag == f"{W}del":
                    continue
                if child.tag in (f"{W}ins", f"{W}hyperlink", f"{W}smartTag", f"{W}fldSimple"):
                    _walk(child, out)
                elif child.tag == f"{W}sdt":
                    sc = child.find(f"{W}sdtContent")
                    if sc is not None:
                        _walk(sc, out)
                elif child.tag == f"{W}r":
                    if child.find(f"{W}instrText") is not None and child.find(f"{W}t") is None:
                        continue
                    for sub in child:
                        if sub.tag == f"{W}t" and sub.text:
                            out.append(sub.text)
                        elif sub.tag == f"{W}tab":
                            out.append("\t")

        _walk(p_el, chunks)
        joined = "".join(chunks)
        if ignore_toc_placeholder and joined == TOC_PLACEHOLDER_TEXT:
            continue
        texts.append(joined)
    return texts


def _collect_body_paragraphs_in_doc_order(body: etree._Element) -> list[etree._Element]:
    """Return all w:p elements in the exact same order as build_model."""
    result: list[etree._Element] = []

    def _walk(container: etree._Element) -> None:
        for child in container:
            if child.tag == f"{W}p":
                result.append(child)
            elif child.tag == f"{W}tbl":
                result.extend(child.findall(f".//{W}p"))
            elif child.tag == f"{W}sdt":
                sc = child.find(f"{W}sdtContent")
                if sc is not None:
                    _walk(sc)

    _walk(body)
    return result


def _fix_r01_margins(
    doc_root: etree._Element,
    profile: Profile,
    applied: list[dict[str, str]],
) -> bool:
    body = doc_root.find(f"{W}body")
    if body is None:
        return False

    sect_els: list[etree._Element] = []
    for p_el in body.findall(f".//{W}p"):
        sp = p_el.find(f"{W}pPr/{W}sectPr")
        if sp is not None:
            sect_els.append(sp)
    body_sect = body.find(f"{W}sectPr")
    if body_sect is not None:
        sect_els.append(body_sect)

    if not sect_els:
        return False

    exp = profile.page.margins_cm
    twips_map = {
        "top": str(round(exp.top * TWIPS_PER_CM)),
        "bottom": str(round(exp.bottom * TWIPS_PER_CM)),
        "left": str(round(exp.left * TWIPS_PER_CM)),
        "right": str(round(exp.right * TWIPS_PER_CM)),
    }

    before_parts: list[str] = []
    for idx, sp in enumerate(sect_els):
        pg_mar = _get_or_create(sp, f"{W}pgMar")
        old_vals = []
        for side in ("top", "bottom", "left", "right"):
            raw = pg_mar.get(f"{W}{side}")
            old_cm = f"{int(raw) / TWIPS_PER_CM:.2f}" if raw and raw.isdigit() else "?"
            old_vals.append(f"{side}={old_cm}cm")
            pg_mar.set(f"{W}{side}", twips_map[side])
        before_parts.append(f"Section {idx + 1} ({', '.join(old_vals)})")

    applied.append(
        {
            "rule_id": "R01",
            "change": f"Set page margins on {len(sect_els)} section(s) to profile values.",
            "before": "; ".join(before_parts[:3]),
            "after": (
                f"top={exp.top}cm, bottom={exp.bottom}cm, left={exp.left}cm, right={exp.right}cm"
            ),
        }
    )
    return True


def _find_style(styles_root: etree._Element, style_id: str) -> etree._Element | None:
    for st in styles_root.findall(f"{W}style"):
        if st.get(f"{W}styleId") == style_id:
            return st
    return None


def _find_default_paragraph_style(styles_root: etree._Element) -> etree._Element | None:
    for st in styles_root.findall(f"{W}style"):
        if st.get(f"{W}type") == "paragraph" and st.get(f"{W}default") in ("1", "true"):
            return st
    return _find_style(styles_root, "Normal")


def _set_rpr_font_and_size(rpr: etree._Element, font: str, size_pt: float) -> None:
    rfonts = _get_or_create(rpr, f"{W}rFonts")
    for attr in list(rfonts.attrib):
        del rfonts.attrib[attr]
    rfonts.set(f"{W}ascii", font)
    rfonts.set(f"{W}hAnsi", font)
    rfonts.set(f"{W}cs", font)
    rfonts.set(f"{W}eastAsia", font)

    half_pts = str(round(size_pt * 2))
    sz = _get_or_create(rpr, f"{W}sz")
    sz.set(f"{W}val", half_pts)
    sz_cs = _get_or_create(rpr, f"{W}szCs")
    sz_cs.set(f"{W}val", half_pts)


def _fix_r02_body_font(
    doc_root: etree._Element,
    styles_root: etree._Element | None,
    model: DocModel,
    profile: Profile,
    applied: list[dict[str, str]],
) -> bool:
    body = doc_root.find(f"{W}body")
    if body is None:
        return False

    target_font = profile.body.font
    target_size = profile.body.size_pt
    normal_style_id = "Normal"

    if styles_root is not None:
        normal = _find_default_paragraph_style(styles_root)
        if normal is not None:
            normal_style_id = normal.get(f"{W}styleId") or "Normal"
            rpr = _get_or_create(normal, f"{W}rPr")
            _set_rpr_font_and_size(rpr, target_font, target_size)

    p_elements = _collect_body_paragraphs_in_doc_order(body)
    fixed_para_count = 0
    for p_info in model.paragraphs:
        if not p_info.is_body or p_info.index >= len(p_elements):
            continue
        p_el = p_elements[p_info.index]
        uses_normal = p_info.style_id in (None, normal_style_id)

        # Clean paragraph-level rPr font/size overrides
        p_rpr = p_el.find(f"{W}pPr/{W}rPr")
        if p_rpr is not None:
            for tag in (f"{W}rFonts", f"{W}sz", f"{W}szCs"):
                child = p_rpr.find(tag)
                if child is not None:
                    p_rpr.remove(child)

        for r_el in p_el.findall(f".//{W}r"):
            rpr = r_el.find(f"{W}rPr")
            if uses_normal and styles_root is not None:
                if rpr is not None:
                    for tag in (f"{W}rFonts", f"{W}sz", f"{W}szCs"):
                        child = rpr.find(tag)
                        if child is not None:
                            rpr.remove(child)
            else:
                rpr = _get_or_create(r_el, f"{W}rPr", insert_first=True)
                _set_rpr_font_and_size(rpr, target_font, target_size)
        fixed_para_count += 1

    applied.append(
        {
            "rule_id": "R02",
            "change": f"Updated Normal style and {fixed_para_count} body paragraph(s) to profile font.",
            "before": "Non-matching body font/size overrides",
            "after": f"{target_font} {target_size:g} pt",
        }
    )
    return True


def _set_ppr_spacing(ppr: etree._Element, line_spacing: float, space_after_pt: float) -> None:
    spacing = _get_or_create(ppr, f"{W}spacing")
    for attr in (f"{W}afterAutospacing", f"{W}lineRule", f"{W}line", f"{W}after"):
        if attr in spacing.attrib:
            del spacing.attrib[attr]
    spacing.set(f"{W}line", str(round(line_spacing * 240)))
    spacing.set(f"{W}lineRule", "auto")
    spacing.set(f"{W}after", str(round(space_after_pt * 20)))


def _fix_r03_spacing(
    doc_root: etree._Element,
    styles_root: etree._Element | None,
    model: DocModel,
    profile: Profile,
    applied: list[dict[str, str]],
) -> bool:
    body = doc_root.find(f"{W}body")
    if body is None:
        return False

    target_line = profile.body.line_spacing
    target_after = profile.body.space_after_pt
    normal_style_id = "Normal"

    if styles_root is not None:
        normal = _find_default_paragraph_style(styles_root)
        if normal is not None:
            normal_style_id = normal.get(f"{W}styleId") or "Normal"
            ppr = _get_or_create(normal, f"{W}pPr")
            _set_ppr_spacing(ppr, target_line, target_after)

    p_elements = _collect_body_paragraphs_in_doc_order(body)
    fixed_para_count = 0
    for p_info in model.paragraphs:
        if not p_info.is_body or p_info.index >= len(p_elements):
            continue
        p_el = p_elements[p_info.index]
        uses_normal = p_info.style_id in (None, normal_style_id)
        ppr = p_el.find(f"{W}pPr")

        if uses_normal and styles_root is not None:
            if ppr is not None:
                sp = ppr.find(f"{W}spacing")
                if sp is not None:
                    ppr.remove(sp)
        else:
            ppr = _get_or_create(p_el, f"{W}pPr", insert_first=True)
            _set_ppr_spacing(ppr, target_line, target_after)
        fixed_para_count += 1

    applied.append(
        {
            "rule_id": "R03",
            "change": f"Updated Normal style and {fixed_para_count} body paragraph(s) spacing.",
            "before": "Non-matching body line/paragraph spacing",
            "after": f"line spacing {target_line:g}x, space-after {target_after:g} pt",
        }
    )
    return True


def _fix_r06_heading_format(
    doc_root: etree._Element,
    styles_root: etree._Element | None,
    model: DocModel,
    profile: Profile,
    applied: list[dict[str, str]],
    skipped: list[dict[str, str]],
) -> bool:
    body = doc_root.find(f"{W}body")
    if body is None:
        return False

    real_headings = [p for p in model.paragraphs if p.is_real_heading]
    pseudo_headings = [p for p in model.paragraphs if p.is_pseudo_heading]

    if pseudo_headings:
        skipped.append(
            {
                "rule_id": "R06",
                "reason": (
                    f"{len(pseudo_headings)} pseudo-heading(s) were not auto-formatted; "
                    "convert them to Word Heading styles manually (R04)."
                ),
            }
        )

    if not real_headings:
        return False

    p_elements = _collect_body_paragraphs_in_doc_order(body)
    updated_styles: set[str] = set()
    updated_count = 0

    for p_info in real_headings:
        level = p_info.real_heading_level
        if level is None:
            continue
        cfg = profile.headings.levels.get(str(level))
        if cfg is None:
            continue

        half_pts = str(round(cfg.size_pt * 2))

        # Update heading style definition if present
        if styles_root is not None and p_info.style_id and p_info.style_id not in updated_styles:
            st = _find_style(styles_root, p_info.style_id)
            if st is not None:
                rpr = _get_or_create(st, f"{W}rPr")
                sz = _get_or_create(rpr, f"{W}sz")
                sz.set(f"{W}val", half_pts)
                sz_cs = _get_or_create(rpr, f"{W}szCs")
                sz_cs.set(f"{W}val", half_pts)
                b_el = _get_or_create(rpr, f"{W}b")
                b_el.set(f"{W}val", "1" if cfg.bold else "0")
                caps_el = rpr.find(f"{W}caps")
                if cfg.case == "upper":
                    if caps_el is None:
                        caps_el = etree.SubElement(rpr, f"{W}caps")
                    caps_el.set(f"{W}val", "1")
                elif caps_el is not None:
                    rpr.remove(caps_el)
                updated_styles.add(p_info.style_id)

        # Clear conflicting direct overrides on heading runs
        if p_info.index < len(p_elements):
            p_el = p_elements[p_info.index]
            for r_el in p_el.findall(f".//{W}r"):
                rpr = r_el.find(f"{W}rPr")
                if rpr is not None:
                    for tag in (f"{W}sz", f"{W}szCs", f"{W}b", f"{W}caps"):
                        child = rpr.find(tag)
                        if child is not None:
                            rpr.remove(child)
            updated_count += 1

    if updated_count > 0 or updated_styles:
        applied.append(
            {
                "rule_id": "R06",
                "change": (
                    f"Updated {len(updated_styles)} heading style(s) and cleared conflicting "
                    f"direct formatting on {updated_count} real heading(s)."
                ),
                "before": "Non-matching heading style size/weight/caps",
                "after": "Profile heading size, bold, and uppercase properties applied",
            }
        )
        return True
    return False


def _make_page_field_paragraph(align: str) -> etree._Element:
    p = etree.Element(f"{W}p")
    ppr = etree.SubElement(p, f"{W}pPr")
    jc = etree.SubElement(ppr, f"{W}jc")
    jc.set(f"{W}val", align)
    fld = etree.SubElement(p, f"{W}fldSimple")
    fld.set(f"{W}instr", " PAGE ")
    r = etree.SubElement(fld, f"{W}r")
    t = etree.SubElement(r, f"{W}t")
    t.text = "1"
    return p


def _next_rel_id(rels_root: etree._Element) -> str:
    used = {el.get("Id") for el in rels_root}
    idx = 1
    while f"rId{idx}" in used:
        idx += 1
    return f"rId{idx}"


def _ensure_content_type_override(ct_root: etree._Element, part_name: str, content_type: str) -> None:
    norm = part_name if part_name.startswith("/") else f"/{part_name}"
    for el in ct_root:
        if el.tag.endswith("Override") and el.get("PartName") == norm:
            return
    ov = etree.SubElement(ct_root, f"{{{_CT_NS}}}Override")
    ov.set("PartName", norm)
    ov.set("ContentType", content_type)


def _fix_r07_page_numbers(
    doc_root: etree._Element,
    rels_root: etree._Element,
    ct_root: etree._Element,
    extra_parts: dict[str, bytes],
    existing_parts: dict[str, bytes],
    profile: Profile,
    applied: list[dict[str, str]],
) -> bool:
    body = doc_root.find(f"{W}body")
    if body is None:
        return False

    area, align = profile.page_numbers.position.split("_", 1)  # footer|header, left|center|right
    ref_tag = f"{W}footerReference" if area == "footer" else f"{W}headerReference"
    root_tag = f"{W}ftr" if area == "footer" else f"{W}hdr"
    rel_type = _FOOTER_REL_TYPE if area == "footer" else _HEADER_REL_TYPE
    ct_val = _FOOTER_CT if area == "footer" else _HEADER_CT

    rels_map = {el.get("Id"): el.get("Target") for el in rels_root if el.get("Id") and el.get("Target")}

    sect_els: list[etree._Element] = []
    for p_el in body.findall(f".//{W}p"):
        sp = p_el.find(f"{W}pPr/{W}sectPr")
        if sp is not None:
            sect_els.append(sp)
    body_sect = body.find(f"{W}sectPr")
    if body_sect is not None:
        sect_els.append(body_sect)

    if not sect_els:
        return False

    updated_sections = 0
    for idx, sp in enumerate(sect_els):
        default_ref = None
        for ref in sp.findall(ref_tag):
            if (ref.get(f"{W}type") or "default") == "default":
                default_ref = ref
                break

        if default_ref is not None:
            rid = default_ref.get(f"{R}id")
            target = rels_map.get(rid or "")
            if target:
                part_path = target.lstrip("/")
                if not part_path.startswith("word/"):
                    part_path = f"word/{part_path}"
                raw = extra_parts.get(part_path) or existing_parts.get(part_path)
                if raw:
                    part_root = etree.fromstring(raw, parser=_xml_parser())
                else:
                    part_root = etree.Element(root_tag, nsmap={"w": W[1:-1]})
                part_root.append(_make_page_field_paragraph(align))
                extra_parts[part_path] = etree.tostring(
                    part_root, xml_declaration=True, encoding="UTF-8", standalone=True
                )
                updated_sections += 1
                continue

        if default_ref is None and idx > 0:
            # No reference of its own: this section already shows the previous section's part
            continue

        # Create a new footer/header part
        part_num = idx + 1
        while f"word/{area}_anvay_{part_num}.xml" in existing_parts or f"word/{area}_anvay_{part_num}.xml" in extra_parts:
            part_num += 1
        rel_target = f"{area}_anvay_{part_num}.xml"
        part_path = f"word/{rel_target}"

        part_root = etree.Element(root_tag, nsmap={"w": W[1:-1]})
        part_root.append(_make_page_field_paragraph(align))
        extra_parts[part_path] = etree.tostring(
            part_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )

        new_rid = _next_rel_id(rels_root)
        rel_el = etree.SubElement(rels_root, f"{{{_REL_NS}}}Relationship")
        rel_el.set("Id", new_rid)
        rel_el.set("Type", rel_type)
        rel_el.set("Target", rel_target)
        rels_map[new_rid] = rel_target

        _ensure_content_type_override(ct_root, f"/{part_path}", ct_val)

        new_ref = etree.Element(ref_tag)
        new_ref.set(f"{W}type", "default")
        new_ref.set(f"{R}id", new_rid)
        sp.insert(0, new_ref)
        updated_sections += 1

    applied.append(
        {
            "rule_id": "R07",
            "change": f"Inserted PAGE field in default {area} ({align}) for {updated_sections} section(s).",
            "before": f"Missing or misaligned PAGE field in {area}",
            "after": f"PAGE field present in {area} ({align})",
        }
    )
    return True


def _make_toc_paragraph() -> etree._Element:
    p = etree.Element(f"{W}p")

    r_begin = etree.SubElement(p, f"{W}r")
    fc_begin = etree.SubElement(r_begin, f"{W}fldChar")
    fc_begin.set(f"{W}fldCharType", "begin")

    r_instr = etree.SubElement(p, f"{W}r")
    instr = etree.SubElement(r_instr, f"{W}instrText")
    instr.set(_XML_SPACE, "preserve")
    instr.text = ' TOC \\o "1-3" \\h \\z \\u '

    r_sep = etree.SubElement(p, f"{W}r")
    fc_sep = etree.SubElement(r_sep, f"{W}fldChar")
    fc_sep.set(f"{W}fldCharType", "separate")

    r_text = etree.SubElement(p, f"{W}r")
    t = etree.SubElement(r_text, f"{W}t")
    t.text = TOC_PLACEHOLDER_TEXT

    r_end = etree.SubElement(p, f"{W}r")
    fc_end = etree.SubElement(r_end, f"{W}fldChar")
    fc_end.set(f"{W}fldCharType", "end")

    return p


def _fix_r09_toc(
    doc_root: etree._Element,
    settings_root: etree._Element | None,
    model: DocModel,
    applied: list[dict[str, str]],
    skipped: list[dict[str, str]],
) -> bool:
    body = doc_root.find(f"{W}body")
    if body is None:
        skipped.append({"rule_id": "R09", "reason": "Document body missing; could not insert TOC safely."})
        return False

    direct_paragraphs = [child for child in body if child.tag == f"{W}p"]
    all_paragraphs = _collect_body_paragraphs_in_doc_order(body)

    insert_after: etree._Element | None = None
    location_desc = ""

    # 1. Look for a paragraph titled "Table of Contents"
    for p_info in model.paragraphs:
        if p_info.in_table:
            continue
        if (
            _normalize_heading_title(p_info.text) == "table of contents"
            and p_info.index < len(all_paragraphs)
        ):
            cand = all_paragraphs[p_info.index]
            if cand.getparent() is body:
                insert_after = cand
                location_desc = "after 'Table of Contents' heading"
                break

    # 2. Fallback: first page break following front matter
    if insert_after is None:
        for p_el in direct_paragraphs:
            has_br = any(br.get(f"{W}type") == "page" for br in p_el.findall(f".//{W}br"))
            has_pbb = p_el.find(f"{W}pPr/{W}pageBreakBefore") is not None
            if has_br or has_pbb:
                insert_after = p_el
                location_desc = "after first page break"
                break

    if insert_after is None:
        skipped.append(
            {
                "rule_id": "R09",
                "reason": "Could not locate a 'Table of Contents' heading or front-matter page break to insert TOC safely.",
            }
        )
        return False

    toc_p = _make_toc_paragraph()
    body_idx = list(body).index(insert_after)
    body.insert(body_idx + 1, toc_p)

    if settings_root is not None:
        upd = _get_or_create(settings_root, f"{W}updateFields")
        upd.set(f"{W}val", "true")

    applied.append(
        {
            "rule_id": "R09",
            "change": f"Inserted updatable TOC field {location_desc} and enabled updateFields on open.",
            "before": "No real Table of Contents field",
            "after": "Updatable TOC field inserted with updateFields=true",
        }
    )
    return True


def fix_report(
    src_path: str | Path,
    dst_path: str | Path,
    profile: dict[str, Any] | Profile,
    check: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply safe automatic fixes on a copy of `src_path`, writing to `dst_path`.

    Never modifies `src_path`. Returns applied/skipped change lists and `text_unchanged`.
    """
    src = Path(src_path)
    dst = Path(dst_path)

    validate_docx(src)
    prof = load_profile(profile)
    check_data = check if check is not None else check_report(src, prof)
    model = build_model(src, required_sections=prof.required_sections)

    status_by_rule = {str(r["rule_id"]): str(r["status"]) for r in check_data["results"]}

    applied: list[dict[str, str]] = []
    skipped: list[dict[str, str]] = []

    # Record failed unsafe rules in skipped
    for r in check_data["results"]:
        rid = str(r["rule_id"])
        if r["status"] == "fail" and rid not in SAFE_RULE_IDS:
            skipped.append({"rule_id": rid, "reason": "Needs a manual change"})

    safe_to_fix = [rid for rid in ("R01", "R02", "R03", "R06", "R07", "R09") if status_by_rule.get(rid) == "fail"]

    dst.parent.mkdir(parents=True, exist_ok=True)
    if not safe_to_fix:
        # Idempotent copy: nothing to change
        shutil.copyfile(src, dst)
        return {"applied": applied, "skipped": skipped, "text_unchanged": True}

    with zipfile.ZipFile(src, "r") as zf:
        existing_parts = {info.filename: zf.read(info.filename) for info in zf.infolist()}

    parser = _xml_parser()
    doc_root = etree.fromstring(existing_parts["word/document.xml"], parser=parser)
    before_texts = _paragraph_texts_from_doc_xml(doc_root)

    styles_root = (
        etree.fromstring(existing_parts["word/styles.xml"], parser=parser)
        if "word/styles.xml" in existing_parts
        else None
    )
    settings_root = (
        etree.fromstring(existing_parts["word/settings.xml"], parser=parser)
        if "word/settings.xml" in existing_parts
        else None
    )
    rels_path = "word/_rels/document.xml.rels"
    rels_root = (
        etree.fromstring(existing_parts[rels_path], parser=parser)
        if rels_path in existing_parts
        else etree.Element(f"{{{_REL_NS}}}Relationships", nsmap={None: _REL_NS})
    )
    ct_root = etree.fromstring(existing_parts["[Content_Types].xml"], parser=parser)

    extra_parts: dict[str, bytes] = {}
    modified_doc = False
    modified_styles = False
    modified_settings = False
    modified_rels = False
    modified_ct = False

    if "R01" in safe_to_fix and _fix_r01_margins(doc_root, prof, applied):
        modified_doc = True

    if "R02" in safe_to_fix and _fix_r02_body_font(doc_root, styles_root, model, prof, applied):
        modified_doc = True
        modified_styles = styles_root is not None

    if "R03" in safe_to_fix and _fix_r03_spacing(doc_root, styles_root, model, prof, applied):
        modified_doc = True
        modified_styles = styles_root is not None

    if "R06" in safe_to_fix and _fix_r06_heading_format(
        doc_root, styles_root, model, prof, applied, skipped
    ):
        modified_doc = True
        modified_styles = styles_root is not None

    if "R07" in safe_to_fix and _fix_r07_page_numbers(
        doc_root, rels_root, ct_root, extra_parts, existing_parts, prof, applied
    ):
        modified_doc = True
        modified_rels = True
        modified_ct = True

    if "R09" in safe_to_fix and _fix_r09_toc(doc_root, settings_root, model, applied, skipped):
        modified_doc = True
        modified_settings = settings_root is not None

    after_texts = _paragraph_texts_from_doc_xml(doc_root, ignore_toc_placeholder=True)
    text_unchanged = before_texts == after_texts

    # Prepare updated parts (preserving all untouched entries byte-for-byte)
    updated_parts: dict[str, bytes] = dict(extra_parts)
    if modified_doc:
        updated_parts["word/document.xml"] = etree.tostring(
            doc_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
    if modified_styles and styles_root is not None:
        updated_parts["word/styles.xml"] = etree.tostring(
            styles_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
    if modified_settings and settings_root is not None:
        updated_parts["word/settings.xml"] = etree.tostring(
            settings_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
    if modified_rels:
        updated_parts[rels_path] = etree.tostring(
            rels_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )
    if modified_ct:
        updated_parts["[Content_Types].xml"] = etree.tostring(
            ct_root, xml_declaration=True, encoding="UTF-8", standalone=True
        )

    # Write output ZIP preserving original entry order and compression
    with zipfile.ZipFile(src, "r") as zin, zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zout:
        written: set[str] = set()
        for info in zin.infolist():
            name = info.filename
            data = updated_parts.get(name, existing_parts[name])
            zout.writestr(info, data)
            written.add(name)
        for name, data in updated_parts.items():
            if name not in written:
                zout.writestr(name, data)

    return {
        "applied": applied,
        "skipped": skipped,
        "text_unchanged": text_unchanged,
    }
