"""R06: Heading size, weight, and case per level match the profile."""

from __future__ import annotations

import re

from ..catalogue import FONT_SIZE_TOL_PT
from ..model import DocModel
from ..profile import Profile
from ..styles import UNRESOLVED
from . import RuleResult

_MINOR_TITLE_WORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "as",
        "at",
        "but",
        "by",
        "for",
        "from",
        "in",
        "into",
        "nor",
        "of",
        "on",
        "or",
        "over",
        "per",
        "the",
        "to",
        "up",
        "via",
        "with",
    }
)


def _strip_number_prefix(text: str) -> str:
    return re.sub(
        r"^(?:chapter\s+\d+\s*[:.\-]?\s*|\d+(?:\.\d+)*[.)]?\s+)",
        "",
        text.strip(),
        flags=re.IGNORECASE,
    ).strip()


def _matches_case(text: str, expected_case: str, has_caps_prop: bool) -> bool:
    title = _strip_number_prefix(text)
    alpha_chars = [c for c in title if c.isalpha()]
    if not alpha_chars:
        return True

    if expected_case == "upper":
        return has_caps_prop or title == title.upper()

    if expected_case == "title":
        if has_caps_prop:
            return False
        words = re.findall(r"[A-Za-z][A-Za-z0-9'\-]*", title)
        if not words:
            return True
        for idx, word in enumerate(words):
            if word.isupper() and len(word) >= 2:
                # Allow acronyms like DBMS, API, SQL
                continue
            if idx > 0 and word.lower() in _MINOR_TITLE_WORDS:
                continue
            if not word[0].isupper():
                return False
        return True

    if expected_case == "sentence":
        if has_caps_prop:
            return False
        first_alpha = next((c for c in title if c.isalpha()), None)
        if first_alpha is None:
            return True
        return first_alpha.isupper() and title != title.upper()

    return True


def check(model: DocModel, profile: Profile) -> RuleResult:
    headings = [p for p in model.paragraphs if p.is_real_heading or p.is_pseudo_heading]
    if not headings:
        return RuleResult(
            rule_id="R06",
            status="cannot_check",
            location_ref=None,
            detail="No headings found to check heading formatting.",
        )

    unresolved_locs: list[str] = []
    mismatches: list[str] = []
    fail_locs: list[str] = []
    ignored_levels: set[int] = set()
    checked_count = 0

    for p in headings:
        level = p.real_heading_level if p.is_real_heading else p.pseudo_heading_level
        if level is None:
            continue
        level_key = str(level)
        cfg = profile.headings.levels.get(level_key)
        if cfg is None:
            ignored_levels.add(level)
            continue

        checked_count += 1
        kind_label = "heading" if p.is_real_heading else "pseudo-heading"

        if p.size_pt is UNRESOLVED or p.bold is UNRESOLVED:
            unresolved_locs.append(f"{kind_label} at {p.location_str()}")
            continue

        issues: list[str] = []
        if abs(float(p.size_pt) - cfg.size_pt) > FONT_SIZE_TOL_PT:
            issues.append(f"size {float(p.size_pt):g} pt (expected {cfg.size_pt:g} pt)")
        if bool(p.bold) != cfg.bold:
            issues.append(f"bold={bool(p.bold)} (expected {cfg.bold})")
        if not _matches_case(p.text, cfg.case, bool(p.caps)):
            issues.append(f"case does not match '{cfg.case}'")

        if issues:
            loc = f"{kind_label} L{level} at {p.location_str()}"
            fail_locs.append(loc)
            mismatches.append(f"{loc}: {', '.join(issues)}")

    if unresolved_locs:
        return RuleResult(
            rule_id="R06",
            status="cannot_check",
            location_ref="; ".join(unresolved_locs[:5]),
            detail=(
                f"Could not resolve font size or bold weight on {len(unresolved_locs)} heading(s)."
            ),
        )

    ignored_note = (
        f" Ignored unconfigured heading level(s): {sorted(ignored_levels)}."
        if ignored_levels
        else ""
    )

    if mismatches:
        shown = "; ".join(mismatches[:5])
        extra = f" (+{len(mismatches) - 5} more)" if len(mismatches) > 5 else ""
        return RuleResult(
            rule_id="R06",
            status="fail",
            location_ref="; ".join(fail_locs[:5]),
            detail=f"{len(mismatches)} heading format mismatch(es): {shown}{extra}.{ignored_note}",
        )

    return RuleResult(
        rule_id="R06",
        status="pass",
        location_ref=None,
        detail=f"All {checked_count} checked heading(s) match profile size, weight, and case.{ignored_note}",
    )
