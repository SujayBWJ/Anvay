"""R02: Body font family and size match the profile."""

from __future__ import annotations

from collections import Counter

from ..catalogue import FONT_SIZE_TOL_PT
from ..model import DocModel
from ..profile import Profile
from ..styles import UNRESOLVED
from . import RuleResult


def check(model: DocModel, profile: Profile) -> RuleResult:
    body_paras = [p for p in model.paragraphs if p.is_body]
    if not body_paras:
        return RuleResult(
            rule_id="R02",
            status="cannot_check",
            location_ref=None,
            detail="No body text paragraphs found to check font family and size.",
        )

    exp_font = profile.body.font
    exp_font_lower = exp_font.strip().lower()
    exp_size = profile.body.size_pt

    unresolved_locs: list[str] = []
    wrong_values: Counter[str] = Counter()
    fail_locs: list[str] = []
    fail_run_count = 0

    for p in body_paras:
        para_failed = False
        for r in p.runs:
            if not r.text.strip():
                continue
            if r.font_family is UNRESOLVED or r.size_pt is UNRESOLVED:
                unresolved_locs.append(p.location_str())
                break
            font_ok = isinstance(r.font_family, str) and r.font_family.strip().lower() == exp_font_lower
            size_ok = isinstance(r.size_pt, (int, float)) and abs(r.size_pt - exp_size) <= FONT_SIZE_TOL_PT
            if not font_ok or not size_ok:
                fail_run_count += 1
                wrong_values[f"{r.font_family} {r.size_pt:g} pt"] += 1
                para_failed = True
        if para_failed:
            fail_locs.append(p.location_str())

    if unresolved_locs:
        return RuleResult(
            rule_id="R02",
            status="cannot_check",
            location_ref="; ".join(unresolved_locs[:5]),
            detail=(
                f"Could not resolve effective font or size on {len(unresolved_locs)} body paragraph(s) "
                f"(broken style chain or missing theme font)."
            ),
        )

    boundary_note = (
        " (Note: no title-page boundary found; all non-heading paragraphs checked.)"
        if model.no_title_boundary
        else ""
    )

    if fail_run_count > 0:
        dominant_val, dominant_cnt = wrong_values.most_common(1)[0]
        examples = "; ".join(fail_locs[:5])
        extra = f" (+{len(fail_locs) - 5} more)" if len(fail_locs) > 5 else ""
        return RuleResult(
            rule_id="R02",
            status="fail",
            location_ref="; ".join(fail_locs[:5]),
            detail=(
                f"Expected {exp_font} {exp_size:g} pt; found {fail_run_count} non-matching run(s) "
                f"across {len(fail_locs)} paragraph(s) (most common: {dominant_val}, {dominant_cnt} run(s)). "
                f"Examples: {examples}{extra}.{boundary_note}"
            ),
        )

    return RuleResult(
        rule_id="R02",
        status="pass",
        location_ref=None,
        detail=(
            f"All {len(body_paras)} body paragraph(s) use {exp_font} {exp_size:g} pt.{boundary_note}"
        ),
    )
