"""R09: A real, updatable Table of Contents field exists."""

from __future__ import annotations

from ..model import DocModel
from ..profile import Profile
from . import RuleResult


def check(model: DocModel, profile: Profile) -> RuleResult:
    if not profile.toc.required:
        return RuleResult(
            rule_id="R09",
            status="pass",
            location_ref=None,
            detail="Table of Contents is not required by this profile.",
        )

    if model.toc_parse_error:
        return RuleResult(
            rule_id="R09",
            status="cannot_check",
            location_ref=None,
            detail="Could not parse Word field structures to verify the Table of Contents.",
        )

    if profile.toc.as_field:
        if model.has_toc_field:
            return RuleResult(
                rule_id="R09",
                status="pass",
                location_ref=None,
                detail="A real, updatable Table of Contents field is present.",
            )
        return RuleResult(
            rule_id="R09",
            status="fail",
            location_ref=None,
            detail=(
                "No real Table of Contents field (TOC) was found. "
                "A plain-text table of contents does not satisfy this rule."
            ),
        )

    # If as_field is False, accept either a TOC field or a heading titled Table of Contents
    has_toc_heading = any(
        (p.is_real_heading or p.is_pseudo_heading)
        and p.text.strip().lower() == "table of contents"
        for p in model.paragraphs
    )
    if model.has_toc_field or has_toc_heading:
        return RuleResult(
            rule_id="R09",
            status="pass",
            location_ref=None,
            detail="Table of Contents is present.",
        )
    return RuleResult(
        rule_id="R09",
        status="fail",
        location_ref=None,
        detail="No Table of Contents found.",
    )
