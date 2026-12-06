"""R04: Chapter and section titles use real Heading styles, not manual bold."""

from __future__ import annotations

from ..model import DocModel
from ..profile import Profile
from . import RuleResult


def check(model: DocModel, profile: Profile) -> RuleResult:
    real_headings = [p for p in model.paragraphs if p.is_real_heading]
    pseudo_headings = [p for p in model.paragraphs if p.is_pseudo_heading]

    if not real_headings and not pseudo_headings:
        return RuleResult(
            rule_id="R04",
            status="cannot_check",
            location_ref=None,
            detail="No real headings or pseudo-headings were found in the document.",
        )

    if pseudo_headings:
        locs = [f"pseudo-heading at {p.location_str()}" for p in pseudo_headings]
        shown = "; ".join(locs[:5])
        extra = f" (+{len(locs) - 5} more)" if len(locs) > 5 else ""
        return RuleResult(
            rule_id="R04",
            status="fail",
            location_ref="; ".join(locs[:5]),
            detail=(
                f"Found {len(pseudo_headings)} pseudo-heading(s) styled manually instead of using "
                f"Word Heading styles: {shown}{extra}."
            ),
        )

    return RuleResult(
        rule_id="R04",
        status="pass",
        location_ref=None,
        detail=f"All {len(real_headings)} heading(s) use real Word Heading styles.",
    )
