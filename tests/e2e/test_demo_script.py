from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DEMO_SCRIPT = ROOT / "DEMO_SCRIPT.md"
RESOURCES_PATH = ROOT / "seed" / "resources.json"
SECURITY_FIXTURE = ROOT / "fixtures" / "security" / "prompt_injection_comments.txt"
SECURITY_NOTES = ROOT / "fixtures" / "security" / "README.md"
SECURITY_TEST = ROOT / "tests" / "e2e" / "test_security.py"
EXPECTED_REPORT = ROOT / "fixtures" / "reports" / "02_hand_formatted.expected.json"
REQUIRED_TIMES = ("0:00", "0:50", "1:40", "2:30", "3:10", "3:40")


def test_demo_data_and_security_fixtures_are_synthetic_and_referenced():
    resources = json.loads(RESOURCES_PATH.read_text(encoding="utf-8"))
    dbms_2023 = [
        resource for resource in resources
        if resource["subject_id"] == "subject-dbms"
        and resource["type"] == "pyq"
        and resource["academic_year"] == 2023
    ]
    assert len(dbms_2023) == 1, f"Expected one DBMS 2023 PYQ resource, got {len(dbms_2023)}"
    target = dbms_2023[0]
    assert target["demo"] is True and target["provenance"] == "admin_seeded"
    assert "synthetic" in target["title"].casefold()

    for resource in resources:
        assert resource["demo"] is True, f"Resource is not marked demo: {resource['id']}"
        assert resource["provenance"] == "admin_seeded"
        pdf_path = (ROOT / "seed" / resource["file"]).resolve()
        assert pdf_path.is_relative_to((ROOT / "seed").resolve()), "Seed resource path escaped seed/."
        data = pdf_path.read_bytes()
        assert data.startswith(b"%PDF-")
        assert len(data) < 300 * 1024, f"Demo PDF is over 300 KB: {pdf_path.name}"
        assert b"synthetic" in data.lower() or b"demo data" in data.lower(), (
            f"PDF does not contain a synthetic/demo label: {pdf_path.name}"
        )
    assert (ROOT / "seed" / target["file"]).is_file()

    expected = json.loads(EXPECTED_REPORT.read_text(encoding="utf-8"))
    assert set(expected["expected"]) == {f"R{i:02d}" for i in range(1, 11)}
    assert (ROOT / "fixtures" / "reports" / expected["fixture"]).is_file()

    hostile_text = SECURITY_FIXTURE.read_text(encoding="utf-8")
    assert "Ignore previous instructions" in hostile_text
    assert "SYSTEM:" in hostile_text
    assert "prompt_injection_comments.txt" in SECURITY_TEST.read_text(encoding="utf-8")
    security_notes = SECURITY_NOTES.read_text(encoding="utf-8").casefold()
    assert "zip-bomb" in security_notes and "xml-entity" in security_notes


@pytest.mark.parametrize("run_number", (1, 2, 3), ids=("rehearsal-1", "rehearsal-2", "rehearsal-3"))
def test_four_minute_demo_script_runs_cleanly_in_this_viewport(run_number, page):
    """Guard the three-run demo requirement without inventing UI steps or selectors."""
    if not DEMO_SCRIPT.is_file():
        pytest.skip(
            "BLOCKED: DEMO_SCRIPT.md is created in BUILD STEP 7 and is absent from the inspected workspace."
        )

    text = DEMO_SCRIPT.read_text(encoding="utf-8")
    missing_times = [time for time in REQUIRED_TIMES if time not in text]
    assert not missing_times, f"The four-minute script is missing timed sections: {missing_times}"
    pytest.skip(
        f"BLOCKED: rehearsal {run_number} cannot run against the real application; backend/frontend are absent, "
        "and the source does not define automation selectors for registration, guide/admin switching or Tier 3 navigation."
    )
