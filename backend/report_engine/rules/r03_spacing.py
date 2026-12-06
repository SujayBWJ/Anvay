"""R03: Line spacing and paragraph spacing of body text match the profile."""

from __future__ import annotations

from ..catalogue import LINE_SPACING_TOL, SPACE_AFTER_TOL_PT
from ..model import DocModel
from ..profile import Profile
from ..styles import UNRESOLVED
from . import RuleResult


def check(model: DocModel, profile: Profile) -> RuleResult:
    body_paras = [p for p in model.paragraphs if p.is_body]
    if not body_paras:
        return RuleResult(
            rule_id="R03",
            status="cannot_check",
            location_ref=None,
            detail="No body text paragraphs found to check spacing.",
        )

    exp_line = profile.body.line_spacing
    exp_after = profile.body.space_after_pt

    unresolved_locs: list[str] = []
    exact_locs: list[str] = []
    fail_details: list[str] = []
    fail_locs: list[str] = []

    for p in body_paras:
        if p.line_spacing is UNRESOLVED or p.space_after_pt is UNRESOLVED:
            unresolved_locs.append(p.location_str())
            continue
        if p.line_spacing_exact:
            exact_locs.append(p.location_str())
            continue

        line_ok = abs(float(p.line_spacing) - exp_line) <= LINE_SPACING_TOL
        after_ok = abs(float(p.space_after_pt) - exp_after) <= SPACE_AFTER_TOL_PT
        if not line_ok or not after_ok:
            issues: list[str] = []
            if not line_ok:
                issues.append(f"line spacing {float(p.line_spacing):.2f} (expected {exp_line:g})")
            if not after_ok:
                issues.append(f"space-after {float(p.space_after_pt):.1f} pt (expected {exp_after:g} pt)")
            fail_locs.append(p.location_str())
            fail_details.append(f"{p.location_str()}: {', '.join(issues)}")

    if exact_locs:
        return RuleResult(
            rule_id="R03",
            status="cannot_check",
            location_ref="; ".join(exact_locs[:5]),
            detail=(
                f"{len(exact_locs)} body paragraph(s) use exact/at-least point line spacing, "
                f"which cannot be compared reliably to a {exp_line:g}x multiple."
            ),
        )

    if unresolved_locs:
        return RuleResult(
            rule_id="R03",
            status="cannot_check",
            location_ref="; ".join(unresolved_locs[:5]),
            detail=(
                f"Could not resolve effective spacing on {len(unresolved_locs)} body paragraph(s)."
            ),
        )

    boundary_note = (
        " (Note: no title-page boundary found; all non-heading paragraphs checked.)"
        if model.no_title_boundary
        else ""
    )

    if fail_locs:
        shown = "; ".join(fail_details[:5])
        extra = f" (+{len(fail_details) - 5} more)" if len(fail_details) > 5 else ""
        return RuleResult(
            rule_id="R03",
            status="fail",
            location_ref="; ".join(fail_locs[:5]),
            detail=(
                f"{len(fail_locs)} body paragraph(s) have wrong spacing: {shown}{extra}.{boundary_note}"
            ),
        )

    return RuleResult(
        rule_id="R03",
        status="pass",
        location_ref=None,
        detail=(
            f"All {len(body_paras)} body paragraph(s) match line spacing {exp_line:g} "
            f"and space-after {exp_after:g} pt.{boundary_note}"
        ),
    )
