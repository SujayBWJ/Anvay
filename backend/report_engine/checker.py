"""Report checker: validates DOCX, builds model, runs R01..R10 in order."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .catalogue import RULE_NAMES
from .model import build_model
from .profile import Profile, load_profile
from .rules import (
    RuleResult,
    r01_margins,
    r02_body_font,
    r03_spacing,
    r04_heading_styles,
    r05_heading_numbering,
    r06_heading_format,
    r07_page_numbers,
    r08_required_sections,
    r09_toc,
    r10_captions,
)
from .validate import validate_docx

_RULE_MODULES = (
    ("R01", r01_margins),
    ("R02", r02_body_font),
    ("R03", r03_spacing),
    ("R04", r04_heading_styles),
    ("R05", r05_heading_numbering),
    ("R06", r06_heading_format),
    ("R07", r07_page_numbers),
    ("R08", r08_required_sections),
    ("R09", r09_toc),
    ("R10", r10_captions),
)


def check_report(path: str | Path, profile: dict[str, Any] | Profile) -> dict[str, Any]:
    """Validate `path`, run rules R01..R10 against `profile`, and return the check report dict."""
    validate_docx(path)
    prof = load_profile(profile)
    model = build_model(path, required_sections=prof.required_sections)

    results: list[dict[str, object]] = []
    pass_count = 0
    fail_count = 0
    cannot_check_count = 0

    for rule_id, mod in _RULE_MODULES:
        try:
            res: RuleResult = mod.check(model, prof)
            row = res.to_dict()
        except Exception:  # noqa: BLE001
            row = {
                "rule_id": rule_id,
                "name": RULE_NAMES[rule_id],
                "status": "cannot_check",
                "location_ref": None,
                "detail": "Could not check this rule.",
                "fixable": False,
            }

        status = str(row["status"])
        if status == "pass":
            pass_count += 1
        elif status == "fail":
            fail_count += 1
        else:
            cannot_check_count += 1

        results.append(row)

    return {
        "profile_id": prof.id,
        "profile_version": prof.version,
        "summary": {
            "pass": pass_count,
            "fail": fail_count,
            "cannot_check": cannot_check_count,
            "total": len(results),
        },
        "warnings": list(model.warnings),
        "results": results,
    }
