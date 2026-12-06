"""R08: Every required section exists, in the profile's order."""

from __future__ import annotations

from ..model import DocModel, _normalize_heading_title
from ..profile import Profile
from . import RuleResult


def check(model: DocModel, profile: Profile) -> RuleResult:
    required = [s.strip() for s in profile.required_sections if s.strip()]
    if not required:
        return RuleResult(
            rule_id="R08",
            status="pass",
            location_ref=None,
            detail="No required sections configured in this profile.",
        )

    headings = [p for p in model.paragraphs if p.is_real_heading or p.is_pseudo_heading]
    if not headings:
        return RuleResult(
            rule_id="R08",
            status="cannot_check",
            location_ref=None,
            detail="Document has no headings or pseudo-headings to match required sections.",
        )

    # Map normalised heading title -> first occurrence (position index, location)
    found_positions: dict[str, tuple[int, str]] = {}
    for pos, p in enumerate(headings):
        norm = _normalize_heading_title(p.text)
        if norm and norm not in found_positions:
            found_positions[norm] = (pos, p.location_str())

    missing: list[str] = []
    present: list[tuple[str, int, str]] = []
    for sec_name in required:
        norm_req = _normalize_heading_title(sec_name)
        if norm_req in found_positions:
            pos, loc = found_positions[norm_req]
            present.append((sec_name, pos, loc))
        else:
            missing.append(sec_name)

    out_of_order: list[str] = []
    misplaced_locs: list[str] = []
    last_pos = -1
    last_name = ""
    for sec_name, pos, loc in present:
        if pos < last_pos:
            out_of_order.append(f"'{sec_name}' appears before '{last_name}'")
            misplaced_locs.append(loc)
        else:
            last_pos = pos
            last_name = sec_name

    if missing or out_of_order:
        parts: list[str] = []
        if missing:
            shown_m = ", ".join(missing[:5])
            extra_m = f" (+{len(missing) - 5} more)" if len(missing) > 5 else ""
            parts.append(f"Missing {len(missing)} required section(s): {shown_m}{extra_m}")
        if out_of_order:
            shown_o = "; ".join(out_of_order[:5])
            extra_o = f" (+{len(out_of_order) - 5} more)" if len(out_of_order) > 5 else ""
            parts.append(f"Out of order ({len(out_of_order)}): {shown_o}{extra_o}")
        loc_ref = "; ".join(misplaced_locs[:5]) if misplaced_locs else None
        return RuleResult(
            rule_id="R08",
            status="fail",
            location_ref=loc_ref,
            detail=". ".join(parts) + ".",
        )

    return RuleResult(
        rule_id="R08",
        status="pass",
        location_ref=None,
        detail=f"All {len(required)} required sections are present in the profile's order.",
    )
