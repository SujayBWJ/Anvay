from __future__ import annotations

import json
import re
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "fixtures" / "reports" / "02_hand_formatted.docx"
EXPECTED_PATH = ROOT / "fixtures" / "reports" / "02_hand_formatted.expected.json"
PROFILE_PATH = ROOT / "fixtures" / "profile.final-year.json"
ERRORS_PATH = ROOT / "fixtures" / "errors" / "errors.expected.json"
EXPECTED = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))
ERRORS = json.loads(ERRORS_PATH.read_text(encoding="utf-8"))
PROFILE = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))


def _revision_upload_path(response, project_id: str) -> bool:
    return (
        response.request.method == "POST"
        and urlparse(response.url).path.rstrip("/").endswith(f"/projects/{project_id}/revisions")
    )


def _select_profile(page, choose_select_option) -> None:
    choose_select_option(page, "profile-select", (PROFILE["name"],))


def _assert_rule_rows(page) -> None:
    for rule_id, expected in EXPECTED["expected"].items():
        row = page.get_by_test_id(f"rule-row-{rule_id}")
        expect(row).to_be_visible()
        expect(row).to_have_attribute("data-status", expected["status"])
        if expected["status"] == "cannot_check":
            assert row.get_attribute("data-status") != "pass"
            expect(row.get_by_text(re.compile(r"^pass$", re.I))).to_have_count(0)


def test_guest_project_report_check_matches_independent_fixture(
    page, guest_session, project_id, base_url, api_url, action_timeout, choose_select_option
):
    page.goto(base_url)
    expect(page.get_by_test_id("guest-banner")).to_be_visible()
    _select_profile(page, choose_select_option)
    upload = page.get_by_test_id("check-upload-input")
    assert REPORT.is_file(), f"Required fixture is missing: {REPORT}"
    upload.set_input_files(str(REPORT))
    with page.expect_response(
        lambda response: _revision_upload_path(response, project_id), timeout=action_timeout
    ) as response_info:
        page.get_by_test_id("run-check-button").click()
    response = response_info.value
    assert 200 <= response.status < 300, f"Report upload/check returned HTTP {response.status}"
    _assert_rule_rows(page)


@pytest.mark.parametrize(
    ("filename", "expected_code"),
    [(name, code) for name, code in sorted(ERRORS.items()) if name in {"legacy.doc", "corrupted.docx", "oversized.docx"}],
    ids=[name for name in sorted(ERRORS) if name in {"legacy.doc", "corrupted.docx", "oversized.docx"}],
)
def test_unsupported_report_files_show_documented_error(
    filename, expected_code, page, project_id, base_url, api_url, action_timeout, choose_select_option
):
    page.goto(base_url)
    _select_profile(page, choose_select_option)
    path = ROOT / "fixtures" / "errors" / filename
    assert path.is_file(), f"Required error fixture is missing: {path}"
    with page.expect_response(
        lambda response: _revision_upload_path(response, project_id), timeout=action_timeout
    ) as response_info:
        page.get_by_test_id("check-upload-input").set_input_files(str(path))
        page.get_by_test_id("run-check-button").click()
    response = response_info.value
    error = response.json()
    assert error["error"]["code"] == expected_code, error
    expect(page.get_by_test_id("error-toast")).to_be_visible()
