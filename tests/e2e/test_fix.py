from __future__ import annotations

import hashlib
import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "fixtures" / "reports" / "02_hand_formatted.docx"
PROFILE_PATH = ROOT / "fixtures" / "profile.final-year.json"
PROFILE_NAME = __import__("json").loads(PROFILE_PATH.read_text(encoding="utf-8"))["name"]


def _is_upload(response, project_id: str) -> bool:
    return response.request.method == "POST" and urlparse(response.url).path.rstrip("/").endswith(
        f"/projects/{project_id}/revisions"
    )


def test_safe_fix_preserves_original_and_downloads_new_revision(
    page, guest_session, project_id, base_url, api_url, action_timeout, choose_select_option
):
    page.goto(base_url)
    choose_select_option(page, "profile-select", (PROFILE_NAME,))
    with page.expect_response(lambda response: _is_upload(response, project_id), timeout=action_timeout) as upload_info:
        page.get_by_test_id("check-upload-input").set_input_files(str(REPORT))
        page.get_by_test_id("run-check-button").click()
    upload_response = upload_info.value
    assert 200 <= upload_response.status < 300, f"Initial upload returned HTTP {upload_response.status}"
    uploaded = upload_response.json()
    original_revision = uploaded["revision"]
    original_id = original_revision["id"]
    original_bytes = REPORT.read_bytes()
    original_hash = hashlib.sha256(original_bytes).hexdigest()
    assert original_revision["sha256"] == original_hash

    with page.expect_response(
        lambda response: response.request.method == "POST"
        and urlparse(response.url).path.rstrip("/").endswith(f"/revisions/{original_id}/fix"),
        timeout=action_timeout,
    ) as fix_info:
        page.get_by_test_id("fix-button").click()
    fix_response = fix_info.value
    assert 200 <= fix_response.status < 300, f"Fix request returned HTTP {fix_response.status}"
    fixed = fix_response.json()
    expect(page.get_by_test_id("before-after-list")).to_be_visible()
    expect(page.get_by_text("Your text was not changed", exact=False)).to_be_visible()
    assert fixed["text_unchanged"] is True

    applied_ids = {entry["rule_id"] for entry in fixed["applied"]}
    assert applied_ids, "The fixture has safe failures; the fixer should report at least one applied rule."
    fixed_results = {entry["rule_id"]:entry for entry in fixed["check_run"]["results"]}
    for rule_id in applied_ids:
        assert fixed_results[rule_id]["status"] == "pass", f"Fixed rule {rule_id} did not pass on re-check."
        expect(page.get_by_test_id(f"rule-row-{rule_id}")).to_have_attribute("data-status", "pass")

    with page.expect_download(timeout=action_timeout) as download_info:
        page.get_by_test_id("download-fixed-button").click()
    download = download_info.value
    downloaded_path = download.path()
    assert downloaded_path is not None and Path(downloaded_path).is_file()
    fixed_bytes = Path(downloaded_path).read_bytes()
    assert fixed_bytes, "The fixed DOCX download was empty."
    assert hashlib.sha256(fixed_bytes).hexdigest() == fixed["revision"]["sha256"]

    # No original-file download test ID is specified in §7.7; use the documented owner API route.
    original_download = page.context.request.get(f"{api_url}/api/revisions/{original_id}/file")
    assert original_download.status == 200, f"Original revision download returned HTTP {original_download.status}"
    assert hashlib.sha256(original_download.body()).hexdigest() == original_hash
    assert fixed["revision"]["id"] != original_id
