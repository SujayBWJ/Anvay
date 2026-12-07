"""R05: Heading numbering is consecutive and consistent across levels."""

from __future__ import annotations

import re

from ..model import DocModel
from ..profile import Profile
from . import RuleResult

_CHAPTER_RE = re.compile(r"^chapter\s+(\d+)\b", re.IGNORECASE)
_DECIMAL_RE = re.compile(r"^(\d+(?:\.\d+)*)(?:[.)]|\s)\s*\S")


def check(model: DocModel, profile: Profile) -> RuleResult:
    headings = [p for p in model.paragraphs if p.is_real_heading or p.is_pseudo_heading]
    if not headings:
        return RuleResult(
            rule_id="R05",
            status="cannot_check",
            location_ref=None,
            detail="No headings found to check numbering.",
        )

    if model.has_complex_numbering:
        return RuleResult(
            rule_id="R05",
            status="cannot_check",
            location_ref=None,
            detail=(
                "Headings use a custom Word automatic-numbering scheme "
                "that cannot be worked out reliably without Word."
            ),
        )

    # Extract explicit decimal / chapter numbers from heading text
    req_set = {s.strip().lower() for s in profile.required_sections}
    numbered: list[tuple[list[int], str, str]] = []  # (parts, style_kind, location)
    style_kinds: set[str] = set()
    unnumbered_chapters = 0
    errors: list[str] = []
    locs: list[str] = []

    for p in headings:
        text = p.numbered_text
        typed = p.text.strip()
        typed_dec = _DECIMAL_RE.match(typed)
        if p.is_pseudo_heading and not p.number_label and (_CHAPTER_RE.match(typed) or typed_dec):
            errors.append(f"Number is typed into ordinary text, not a heading, at {p.location_str()}")
            locs.append(p.location_str())
        elif p.number_label and (
            _CHAPTER_RE.match(typed)
            or (typed_dec and typed_dec.group(1) == p.number_label.rstrip(".):"))
        ):
            errors.append(f"Heading has both an automatic and a typed number at {p.location_str()}")
            locs.append(p.location_str())
        m_ch = _CHAPTER_RE.match(text)
        m_dec = _DECIMAL_RE.match(text)
        if m_ch:
            numbered.append(([int(m_ch.group(1))], "chapter", p.location_str()))
            style_kinds.add("chapter")
        elif m_dec:
            parts = [int(x) for x in m_dec.group(1).split(".")]
            has_trailing_dot = text[len(m_dec.group(1)) : len(m_dec.group(1)) + 1] == "."
            kind = "dot_suffix" if (len(parts) == 1 and has_trailing_dot) else "decimal"
            numbered.append((parts, kind, p.location_str()))
            if len(parts) == 1:
                style_kinds.add(kind)
        else:
            # Front-matter sections (Certificate, Abstract, etc.) and References are normally unnumbered
            norm = text.lower()
            if norm not in req_set:
                unnumbered_chapters += 1

    if not numbered:
        if profile.headings.numbering.lower() == "decimal" and unnumbered_chapters > 0:
            return RuleResult(
                rule_id="R05",
                status="fail",
                location_ref=headings[0].location_str(),
                detail=(
                    f"Expected {profile.headings.numbering} heading numbering, but none of the "
                    f"{len(headings)} heading(s) have decimal numbers."
                ),
            )
        return RuleResult(
            rule_id="R05",
            status="pass",
            location_ref=None,
            detail="No numbered chapter/section headings found (only unnumbered front/back matter).",
        )

    # Check mixed level-1 styles (e.g. mixing "1. Intro" and "2 Method" or "Chapter 1")
    if "dot_suffix" in style_kinds and "decimal" in style_kinds:
        errors.append("Inconsistent level-1 numbering style (mix of trailing dot '1.' and plain '1')")
        locs.append(numbered[0][2])

    # Track counters per level
    counters: list[int] = []
    seen_tuples: set[tuple[int, ...]] = set()

    for parts, _kind, loc in numbered:
        tup = tuple(parts)
        if tup in seen_tuples:
            errors.append(f"Duplicate heading number {'.'.join(map(str, parts))} at {loc}")
            locs.append(loc)
            continue
        seen_tuples.add(tup)

        depth = len(parts)
        if depth == 1:
            expected_l1 = (counters[0] + 1) if counters else 1
            if parts[0] != expected_l1:
                errors.append(
                    f"Expected level-1 number {expected_l1}, found {parts[0]} at {loc}"
                )
                locs.append(loc)
            counters = [parts[0]]
        else:
            if not counters:
                errors.append(
                    f"Sub-heading {'.'.join(map(str, parts))} appears before any level-1 heading at {loc}"
                )
                locs.append(loc)
                counters = list(parts)
                continue
            # Check parent prefix matches current counters
            parent = parts[:-1]
            if len(parent) > len(counters) or list(parent) != counters[: len(parent)]:
                errors.append(
                    f"Sub-heading {'.'.join(map(str, parts))} does not match parent "
                    f"{'.'.join(map(str, counters))} at {loc}"
                )
                locs.append(loc)
                counters = list(parts)
                continue
            expected_sub = (counters[depth - 1] + 1) if len(counters) >= depth else 1
            if parts[-1] != expected_sub:
                errors.append(
                    f"Expected {'.'.join(map(str, [*parent, expected_sub]))}, "
                    f"found {'.'.join(map(str, parts))} at {loc}"
                )
                locs.append(loc)
            counters = list(parts)

    if errors:
        shown = "; ".join(errors[:5])
        extra = f" (+{len(errors) - 5} more)" if len(errors) > 5 else ""
        return RuleResult(
            rule_id="R05",
            status="fail",
            location_ref="; ".join(locs[:5]),
            detail=f"{len(errors)} heading numbering issue(s): {shown}{extra}.",
        )

    return RuleResult(
        rule_id="R05",
        status="pass",
        location_ref=None,
        detail=f"All {len(numbered)} numbered heading(s) are consecutive and consistent.",
    )
