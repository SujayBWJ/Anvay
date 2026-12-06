"""R01: Page margins in every section match the profile."""

from __future__ import annotations

from ..catalogue import MARGIN_TOL_CM
from ..model import DocModel
from ..profile import Profile
from . import RuleResult


def check(model: DocModel, profile: Profile) -> RuleResult:
    if not model.sections:
        return RuleResult(
            rule_id="R01",
            status="cannot_check",
            location_ref=None,
            detail="No section properties (w:sectPr) found in the document.",
        )

    expected = {
        "top": profile.page.margins_cm.top,
        "bottom": profile.page.margins_cm.bottom,
        "left": profile.page.margins_cm.left,
        "right": profile.page.margins_cm.right,
    }

    mismatches: list[str] = []
    locations: list[str] = []

    for sec in model.sections:
        if sec.page_width_cm is None or sec.page_height_cm is None or sec.margins_cm is None:
            return RuleResult(
                rule_id="R01",
                status="cannot_check",
                location_ref=f"Section {sec.index + 1}",
                detail=f"Section {sec.index + 1} is missing page size or margin settings.",
            )
        for side in ("top", "bottom", "left", "right"):
            found = sec.margins_cm[side]
            exp = expected[side]
            if abs(found - exp) > MARGIN_TOL_CM:
                mismatches.append(
                    f"Section {sec.index + 1} {side}: found {found:.2f} cm, expected {exp:.2f} cm"
                )
                locations.append(f"Section {sec.index + 1} ({side})")

    if mismatches:
        shown = "; ".join(mismatches[:5])
        extra = f" (+{len(mismatches) - 5} more)" if len(mismatches) > 5 else ""
        return RuleResult(
            rule_id="R01",
            status="fail",
            location_ref="; ".join(locations[:5]),
            detail=f"{len(mismatches)} margin mismatch(es): {shown}{extra}.",
        )

    return RuleResult(
        rule_id="R01",
        status="pass",
        location_ref=None,
        detail=(
            f"All {len(model.sections)} section(s) match profile margins "
            f"(top {expected['top']} cm, bottom {expected['bottom']} cm, "
            f"left {expected['left']} cm, right {expected['right']} cm)."
        ),
    )
