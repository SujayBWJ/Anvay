"""R10: Figures and tables have captions in the required pattern with consecutive numbers."""

from __future__ import annotations

import re

from ..model import DocElement, DocModel, ParagraphInfo
from ..profile import Profile
from . import RuleResult


def _compile_caption_pattern(template: str) -> tuple[re.Pattern[str], bool]:
    """Convert a template like 'Figure {chapter}.{n}: {text}' into a regex."""
    uses_chapter = "{chapter}" in template
    # Escape literal pieces while replacing placeholders
    placeholder_re = re.compile(r"(\{chapter\}|\{n\}|\{text\})")
    parts = placeholder_re.split(template)
    regex_parts: list[str] = ["^"]
    for part in parts:
        if part == "{chapter}":
            regex_parts.append(r"(?P<chapter>\d+)")
        elif part == "{n}":
            regex_parts.append(r"(?P<n>\d+)")
        elif part == "{text}":
            regex_parts.append(r"(?P<text>.+)")
        else:
            regex_parts.append(re.escape(part))
    regex_parts.append("$")
    return re.compile("".join(regex_parts)), uses_chapter


_FIGURE_LABEL_RE = re.compile(r"^fig(?:ure|\.|\b)", re.IGNORECASE)
_TABLE_LABEL_RE = re.compile(r"^table\b", re.IGNORECASE)


def _find_adjacent_caption(
    elements: list[DocElement],
    idx: int,
    kind: str,
) -> ParagraphInfo | None:
    """Look for a caption paragraph immediately after or immediately before an element."""
    # Prefer below for figures, above for tables, but accept either adjacent non-empty paragraph
    search_orders = ([1, -1] if kind == "figure" else [-1, 1])
    other_label = _TABLE_LABEL_RE if kind == "figure" else _FIGURE_LABEL_RE

    for direction in search_orders:
        pos = idx + direction
        steps = 0
        while 0 <= pos < len(elements) and steps < 3:
            el = elements[pos]
            if el.kind == "paragraph" and el.paragraph is not None:
                p = el.paragraph
                if not p.text.strip():
                    pos += direction
                    steps += 1
                    continue
                if p.is_caption and not other_label.match(p.text.strip()):
                    return p
                break
            elif el.kind in ("table", "figure"):
                break
            pos += direction
            steps += 1
    return None


def check(model: DocModel, profile: Profile) -> RuleResult:
    if model.figure_count == 0 and model.table_count == 0:
        return RuleResult(
            rule_id="R10",
            status="pass",
            location_ref=None,
            detail="No figures or tables found to caption.",
        )

    fig_re, fig_uses_ch = _compile_caption_pattern(profile.captions.figure)
    tbl_re, tbl_uses_ch = _compile_caption_pattern(profile.captions.table)

    issues: list[str] = []
    locs: list[str] = []

    fig_counters: dict[int | None, int] = {}
    tbl_counters: dict[int | None, int] = {}

    for idx, el in enumerate(model.elements):
        if el.kind not in ("figure", "table"):
            continue

        is_fig = el.kind == "figure"
        pattern = fig_re if is_fig else tbl_re
        uses_ch = fig_uses_ch if is_fig else tbl_uses_ch
        counters = fig_counters if is_fig else tbl_counters
        label = "Figure" if is_fig else "Table"
        template = profile.captions.figure if is_fig else profile.captions.table

        if uses_ch and el.chapter_number is None:
            loc = (
                el.paragraph.location_str()
                if el.paragraph is not None
                else f"Table {el.index + 1}"
            )
            return RuleResult(
                rule_id="R10",
                status="cannot_check",
                location_ref=loc,
                detail=(
                    f"Cannot determine chapter number for {label} at {loc}, "
                    f"which is required by caption pattern '{template}'."
                ),
            )

        caption_p = _find_adjacent_caption(model.elements, idx, el.kind)
        loc = (
            caption_p.location_str()
            if caption_p is not None
            else (
                el.paragraph.location_str()
                if el.paragraph is not None
                else f"Table {el.index + 1}"
            )
        )

        if caption_p is None:
            issues.append(f"{label} at {loc} is missing an adjacent caption")
            locs.append(loc)
            continue

        cap_text = caption_p.text.strip()
        m = pattern.match(cap_text)
        if not m:
            issues.append(
                f"{label} caption '{cap_text[:40]}' does not match pattern '{template}'"
            )
            locs.append(loc)
            continue

        ch_key = el.chapter_number if uses_ch else None
        expected_n = counters.get(ch_key, 0) + 1
        found_n = int(m.group("n"))

        if uses_ch:
            found_ch = int(m.group("chapter"))
            if found_ch != el.chapter_number:
                issues.append(
                    f"{label} caption '{cap_text[:40]}' has chapter {found_ch}, "
                    f"expected chapter {el.chapter_number}"
                )
                locs.append(loc)
                counters[ch_key] = found_n
                continue

        if found_n != expected_n:
            issues.append(
                f"{label} caption '{cap_text[:40]}' is numbered {found_n}, expected {expected_n}"
            )
            locs.append(loc)

        counters[ch_key] = found_n

    if issues:
        shown = "; ".join(issues[:5])
        extra = f" (+{len(issues) - 5} more)" if len(issues) > 5 else ""
        return RuleResult(
            rule_id="R10",
            status="fail",
            location_ref="; ".join(locs[:5]),
            detail=f"{len(issues)} caption issue(s): {shown}{extra}.",
        )

    return RuleResult(
        rule_id="R10",
        status="pass",
        location_ref=None,
        detail=(
            f"All {model.figure_count} figure(s) and {model.table_count} table(s) "
            f"have valid, consecutively numbered captions."
        ),
    )
