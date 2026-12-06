"""R07: A PAGE field is present in the required footer or header position."""

from __future__ import annotations

from ..model import DocModel
from ..profile import Profile
from . import RuleResult


def check(model: DocModel, profile: Profile) -> RuleResult:
    if not profile.page_numbers.required:
        return RuleResult(
            rule_id="R07",
            status="pass",
            location_ref=None,
            detail="Page numbers are not required by this profile.",
        )

    if not model.sections:
        return RuleResult(
            rule_id="R07",
            status="cannot_check",
            location_ref=None,
            detail="No sections found to check page numbers.",
        )

    area, expected_align = profile.page_numbers.position.split("_", 1)  # footer|header, left|center|right

    issues: list[str] = []
    locs: list[str] = []

    for sec in model.sections:
        parts = sec.footers if area == "footer" else sec.headers
        default_parts = [pt for pt in parts if pt.ref_type == "default"]

        if any(not pt.readable for pt in default_parts):
            return RuleResult(
                rule_id="R07",
                status="cannot_check",
                location_ref=f"Section {sec.index + 1}",
                detail=f"Section {sec.index + 1} default {area} part is missing or unreadable.",
            )

        if not default_parts:
            issues.append(f"Section {sec.index + 1} has no default {area} with a PAGE field")
            locs.append(f"Section {sec.index + 1}")
            continue

        part = default_parts[0]
        if not part.has_page_field:
            issues.append(f"Section {sec.index + 1} default {area} has no PAGE field")
            locs.append(f"Section {sec.index + 1}")
            continue

        if expected_align not in part.page_field_alignments:
            found_str = ", ".join(part.page_field_alignments)
            issues.append(
                f"Section {sec.index + 1} PAGE field in {area} is aligned {found_str} "
                f"(expected {expected_align})"
            )
            locs.append(f"Section {sec.index + 1}")

    if issues:
        shown = "; ".join(issues[:5])
        extra = f" (+{len(issues) - 5} more)" if len(issues) > 5 else ""
        return RuleResult(
            rule_id="R07",
            status="fail",
            location_ref="; ".join(locs[:5]),
            detail=f"{len(issues)} page-number issue(s): {shown}{extra}.",
        )

    return RuleResult(
        rule_id="R07",
        status="pass",
        location_ref=None,
        detail=(
            f"All {len(model.sections)} section(s) have a PAGE field in the "
            f"{area} ({expected_align})."
        ),
    )
