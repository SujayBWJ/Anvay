"""Fixture-suite hook: runs against fixtures/reports/*.docx when Part 4 fixtures exist."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from report_engine import check_report
from report_engine.tests._builders import SAMPLE_PROFILE

REPO_ROOT = Path(__file__).resolve().parents[3]
FIXTURES_DIR = REPO_ROOT / "fixtures" / "reports"
SEED_PROFILE_PATH = REPO_ROOT / "seed" / "profiles" / "final-year-project.v1.json"


def _load_fixture_profile() -> dict:
    if SEED_PROFILE_PATH.exists():
        return json.loads(SEED_PROFILE_PATH.read_text(encoding="utf-8"))
    return SAMPLE_PROFILE


def test_fixture_suite() -> None:
    if not FIXTURES_DIR.exists():
        pytest.skip("fixtures/reports/ not yet present in repository (owned by Part 4).")

    docx_files = sorted(FIXTURES_DIR.glob("*.docx"))
    if not docx_files:
        pytest.skip("No .docx files found under fixtures/reports/.")

    profile = _load_fixture_profile()
    mismatches: list[str] = []
    false_passes: list[str] = []

    for docx_path in docx_files:
        exp_path = docx_path.with_suffix(".expected.json")
        if not exp_path.exists():
            continue
        expected = json.loads(exp_path.read_text(encoding="utf-8"))["expected"]
        expected_map = {rule_id: item["status"] for rule_id, item in expected.items()}
        report = check_report(docx_path, profile)
        actual_map = {r["rule_id"]: r["status"] for r in report["results"]}

        for rule_id, exp_status in expected_map.items():
            act_status = actual_map.get(rule_id)
            if act_status != exp_status:
                mismatches.append(f"{docx_path.name} {rule_id}: expected={exp_status}, actual={act_status}")
                if exp_status != "pass" and act_status == "pass":
                    false_passes.append(f"{docx_path.name} {rule_id}: FALSE PASS (expected {exp_status})")

    assert not false_passes, "False passes detected:\n" + "\n".join(false_passes)
    assert not mismatches, "Fixture mismatches:\n" + "\n".join(mismatches)


def test_long_fixture_has_exactly_two_caption_defects() -> None:
    report = check_report(FIXTURES_DIR / "05_long_with_figures.docx", _load_fixture_profile())
    captions = next(r for r in report["results"] if r["rule_id"] == "R10")
    assert captions["detail"].startswith("2 caption issue(s)")
