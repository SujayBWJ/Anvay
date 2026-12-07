"""Effective OOXML formatting resolution (style chains, docDefaults, theme fonts)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from lxml import etree

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"

W = f"{{{W_NS}}}"
A = f"{{{A_NS}}}"
R = f"{{{R_NS}}}"

MAX_STYLE_DEPTH = 20


class _UnresolvedType:
    """Sentinel indicating a formatting property could not be reliably resolved."""

    def __repr__(self) -> str:
        return "UNRESOLVED"

    def __bool__(self) -> bool:
        return False


UNRESOLVED = _UnresolvedType()


@dataclass
class ThemeFonts:
    major_latin: str | None = None
    minor_latin: str | None = None
    present: bool = False

    def resolve(self, theme_attr: str) -> str | _UnresolvedType:
        if not self.present:
            return UNRESOLVED
        lower = theme_attr.lower()
        if lower.startswith("major"):
            return self.major_latin if self.major_latin else UNRESOLVED
        if lower.startswith("minor"):
            return self.minor_latin if self.minor_latin else UNRESOLVED
        return UNRESOLVED


def parse_theme_fonts(theme_xml: bytes | None) -> ThemeFonts:
    """Extract major/minor Latin typefaces from word/theme/theme1.xml."""
    if not theme_xml:
        return ThemeFonts(present=False)
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        root = etree.fromstring(theme_xml, parser=parser)
    except etree.XMLSyntaxError:
        return ThemeFonts(present=False)

    major = root.find(f".//{A}fontScheme/{A}majorFont/{A}latin")
    minor = root.find(f".//{A}fontScheme/{A}minorFont/{A}latin")
    return ThemeFonts(
        major_latin=major.get("typeface") if major is not None else None,
        minor_latin=minor.get("typeface") if minor is not None else None,
        present=True,
    )


def _parse_bool_toggle(el: etree._Element | None) -> bool | None:
    if el is None:
        return None
    val = el.get(f"{W}val")
    if val is None:
        return True
    return val.lower() not in ("0", "false", "off", "none")


def _extract_rpr_font(rpr: etree._Element | None, theme: ThemeFonts) -> str | _UnresolvedType | None:
    if rpr is None:
        return None
    rfonts = rpr.find(f"{W}rFonts")
    if rfonts is None:
        return None
    # Explicit font attributes take precedence over theme attributes
    for attr in (f"{W}ascii", f"{W}hAnsi", f"{W}cs"):
        val = rfonts.get(attr)
        if val:
            return val
    for attr in (f"{W}asciiTheme", f"{W}hAnsiTheme", f"{W}cstheme"):
        val = rfonts.get(attr)
        if val:
            return theme.resolve(val)
    return None


def _extract_rpr_size_pt(rpr: etree._Element | None) -> float | _UnresolvedType | None:
    if rpr is None:
        return None
    sz = rpr.find(f"{W}sz")
    if sz is None:
        sz = rpr.find(f"{W}szCs")
    if sz is None:
        return None
    val = sz.get(f"{W}val")
    if val is None:
        return UNRESOLVED
    try:
        return float(val) / 2.0
    except ValueError:
        return UNRESOLVED


def _extract_rpr_props(rpr: etree._Element | None, theme: ThemeFonts) -> dict[str, Any]:
    if rpr is None:
        return {}
    props: dict[str, Any] = {}
    font = _extract_rpr_font(rpr, theme)
    if font is not None:
        props["font_family"] = font
    size = _extract_rpr_size_pt(rpr)
    if size is not None:
        props["size_pt"] = size
    bold = _parse_bool_toggle(rpr.find(f"{W}b"))
    if bold is not None:
        props["bold"] = bold
    italic = _parse_bool_toggle(rpr.find(f"{W}i"))
    if italic is not None:
        props["italic"] = italic
    caps = _parse_bool_toggle(rpr.find(f"{W}caps"))
    if caps is not None:
        props["caps"] = caps
    return props


def _extract_ppr_props(ppr: etree._Element | None) -> dict[str, Any]:
    if ppr is None:
        return {}
    props: dict[str, Any] = {}
    spacing = ppr.find(f"{W}spacing")
    if spacing is not None:
        line_val = spacing.get(f"{W}line")
        line_rule = spacing.get(f"{W}lineRule")
        if line_val is not None:
            if line_rule in ("exact", "atLeast"):
                props["line_spacing_exact"] = True
                try:
                    props["line_spacing"] = float(line_val) / 20.0
                except ValueError:
                    props["line_spacing"] = UNRESOLVED
            else:
                props["line_spacing_exact"] = False
                try:
                    props["line_spacing"] = float(line_val) / 240.0
                except ValueError:
                    props["line_spacing"] = UNRESOLVED
        after_auto = spacing.get(f"{W}afterAutospacing")
        after_val = spacing.get(f"{W}after")
        if after_auto in ("1", "true"):
            props["space_after_pt"] = UNRESOLVED
        elif after_val is not None:
            try:
                props["space_after_pt"] = float(after_val) / 20.0
            except ValueError:
                props["space_after_pt"] = UNRESOLVED
        before_val = spacing.get(f"{W}before")
        if before_val is not None:
            try:
                props["space_before_pt"] = float(before_val) / 20.0
            except ValueError:
                props["space_before_pt"] = UNRESOLVED

    jc = ppr.find(f"{W}jc")
    if jc is not None:
        val = jc.get(f"{W}val")
        if val:
            props["alignment"] = val

    ind = ppr.find(f"{W}ind")
    if ind is not None:
        left = ind.get(f"{W}left") or ind.get(f"{W}start")
        if left is not None:
            try:
                props["indent_left_pt"] = float(left) / 20.0
            except ValueError:
                pass

    outline = ppr.find(f"{W}outlineLvl")
    if outline is not None:
        val = outline.get(f"{W}val")
        if val is not None and val.isdigit():
            lvl = int(val)
            if 0 <= lvl <= 8:
                props["outline_level"] = lvl + 1

    if ppr.find(f"{W}pageBreakBefore") is not None:
        val = ppr.find(f"{W}pageBreakBefore").get(f"{W}val")
        props["page_break_before"] = val not in ("0", "false")

    return props


class StyleResolver:
    """Resolves effective paragraph and run formatting across style chains and docDefaults."""

    def __init__(self, styles_xml: bytes | None, theme: ThemeFonts) -> None:
        self.theme = theme
        self.styles_by_id: dict[str, etree._Element] = {}
        self.style_names: dict[str, str] = {}
        self.default_para_style_id: str | None = None
        self.doc_default_rpr: dict[str, Any] = {}
        self.doc_default_ppr: dict[str, Any] = {}
        self.styles_missing = styles_xml is None

        if styles_xml:
            parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
            try:
                root = etree.fromstring(styles_xml, parser=parser)
            except etree.XMLSyntaxError:
                self.styles_missing = True
                return

            doc_defaults = root.find(f"{W}docDefaults")
            if doc_defaults is not None:
                rpr_def = doc_defaults.find(f"{W}rPrDefault/{W}rPr")
                ppr_def = doc_defaults.find(f"{W}pPrDefault/{W}pPr")
                self.doc_default_rpr = _extract_rpr_props(rpr_def, theme)
                self.doc_default_ppr = _extract_ppr_props(ppr_def)

            for style_el in root.findall(f"{W}style"):
                sid = style_el.get(f"{W}styleId")
                if not sid:
                    continue
                self.styles_by_id[sid] = style_el
                name_el = style_el.find(f"{W}name")
                self.style_names[sid] = (
                    name_el.get(f"{W}val", sid) if name_el is not None else sid
                )
                if (
                    style_el.get(f"{W}type") == "paragraph"
                    and style_el.get(f"{W}default") in ("1", "true")
                ):
                    self.default_para_style_id = sid

    def get_style_name(self, style_id: str | None) -> str:
        if not style_id:
            if self.default_para_style_id:
                return self.style_names.get(self.default_para_style_id, "Normal")
            return "Normal"
        return self.style_names.get(style_id, style_id)

    def _walk_style_chain(
        self, start_id: str | None
    ) -> tuple[list[etree._Element], bool]:
        """Return style elements from most-specific to root, plus chain_broken flag."""
        if not start_id:
            return [], False
        if self.styles_missing:
            return [], True

        chain: list[etree._Element] = []
        visited: set[str] = set()
        current_id: str | None = start_id
        depth = 0
        while current_id and depth < MAX_STYLE_DEPTH:
            if current_id in visited:
                return chain, True
            visited.add(current_id)
            el = self.styles_by_id.get(current_id)
            if el is None:
                return chain, True
            chain.append(el)
            based_on = el.find(f"{W}basedOn")
            current_id = based_on.get(f"{W}val") if based_on is not None else None
            depth += 1

        if current_id is not None:
            # Hit max depth without terminating
            return chain, True
        return chain, False

    def resolve_paragraph_props(
        self, p_el: etree._Element
    ) -> tuple[str | None, str, dict[str, Any], dict[str, Any], bool]:
        """Return (style_id, style_name, ppr_props, para_rpr_props, chain_broken)."""
        ppr = p_el.find(f"{W}pPr")
        pstyle_el = ppr.find(f"{W}pStyle") if ppr is not None else None
        style_id = pstyle_el.get(f"{W}val") if pstyle_el is not None else self.default_para_style_id
        style_name = self.get_style_name(style_id)

        chain, chain_broken = self._walk_style_chain(style_id)

        # Merge from least-specific (docDefaults -> root style -> ... -> direct pPr)
        merged_ppr: dict[str, Any] = dict(self.doc_default_ppr)
        merged_rpr: dict[str, Any] = dict(self.doc_default_rpr)

        for style_el in reversed(chain):
            merged_ppr.update(_extract_ppr_props(style_el.find(f"{W}pPr")))
            merged_rpr.update(_extract_rpr_props(style_el.find(f"{W}rPr"), self.theme))

        direct_ppr = _extract_ppr_props(ppr)
        direct_para_rpr = _extract_rpr_props(ppr.find(f"{W}rPr") if ppr is not None else None, self.theme)
        merged_ppr.update(direct_ppr)
        merged_rpr.update(direct_para_rpr)

        # If the style chain was broken, any property not set directly on the paragraph is UNRESOLVED
        if chain_broken:
            for key in ("line_spacing", "space_after_pt"):
                if key not in direct_ppr:
                    merged_ppr[key] = UNRESOLVED

        # Apply Word built-in defaults only when the style chain is intact
        if not chain_broken:
            if "line_spacing" not in merged_ppr:
                merged_ppr["line_spacing"] = 1.0
                merged_ppr["line_spacing_exact"] = False
            if "space_after_pt" not in merged_ppr:
                merged_ppr["space_after_pt"] = 0.0
            if "space_before_pt" not in merged_ppr:
                merged_ppr["space_before_pt"] = 0.0
            if "bold" not in merged_rpr:
                merged_rpr["bold"] = False
            if "italic" not in merged_rpr:
                merged_rpr["italic"] = False
            if "caps" not in merged_rpr:
                merged_rpr["caps"] = False
        else:
            for key in ("font_family", "size_pt", "bold"):
                if key not in direct_para_rpr:
                    merged_rpr[key] = UNRESOLVED

        return style_id, style_name, merged_ppr, merged_rpr, chain_broken

    def resolve_numbering(
        self, p_el: etree._Element, style_id: str | None
    ) -> tuple[str | None, int | None]:
        """Return (numId, ilvl) set on the paragraph or inherited from its style chain."""
        chain, _ = self._walk_style_chain(style_id)
        num_id: str | None = None
        ilvl: int | None = None
        for el in (p_el, *chain):
            num_pr = el.find(f"{W}pPr/{W}numPr")
            if num_pr is None:
                continue
            nid_el = num_pr.find(f"{W}numId")
            ilvl_el = num_pr.find(f"{W}ilvl")
            if ilvl is None and ilvl_el is not None and (ilvl_el.get(f"{W}val") or "").isdigit():
                ilvl = int(ilvl_el.get(f"{W}val"))
            if nid_el is not None:
                num_id = nid_el.get(f"{W}val")
                break
        return num_id, ilvl

    def resolve_run_props(
        self,
        r_el: etree._Element,
        para_rpr: dict[str, Any],
        para_chain_broken: bool,
    ) -> dict[str, Any]:
        """Resolve effective formatting for a single run."""
        rpr = r_el.find(f"{W}rPr")
        rstyle_el = rpr.find(f"{W}rStyle") if rpr is not None else None
        rstyle_id = rstyle_el.get(f"{W}val") if rstyle_el is not None else None

        result = dict(para_rpr)
        r_chain_broken = False
        if rstyle_id:
            r_chain, r_chain_broken = self._walk_style_chain(rstyle_id)
            for style_el in reversed(r_chain):
                result.update(_extract_rpr_props(style_el.find(f"{W}rPr"), self.theme))

        direct_rpr = _extract_rpr_props(rpr, self.theme)
        result.update(direct_rpr)

        if para_chain_broken or r_chain_broken:
            for key in ("font_family", "size_pt", "bold"):
                if key not in direct_rpr:
                    result[key] = UNRESOLVED
        else:
            if "font_family" not in result:
                result["font_family"] = UNRESOLVED
            if "size_pt" not in result:
                result["size_pt"] = UNRESOLVED
            if "bold" not in result:
                result["bold"] = False
            if "italic" not in result:
                result["italic"] = False
            if "caps" not in result:
                result["caps"] = False

        return result
