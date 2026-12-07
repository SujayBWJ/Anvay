from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[2]
COMMENTS_PATH = ROOT / "fixtures" / "guide_comments" / "comments_01.txt"
EXPECTED_PATH = ROOT / "fixtures" / "guide_comments" / "comments_01.expected.json"
REPORT_PATH = ROOT / "fixtures" / "reports" / "02_hand_formatted.docx"
PROFILE = json.loads((ROOT / "fixtures" / "profile.final-year.json").read_text(encoding="utf-8"))
EXPECTED_COMMENTS = json.loads(EXPECTED_PATH.read_text(encoding="utf-8"))


def _collect_records(value, required: set[str]) -> list[dict]:
    """Find documented records without assuming a response envelope."""
    found: list[dict] = []
    if isinstance(value, dict):
        if required.issubset(value):
            found.append(value)
        for child in value.values():
            found.extend(_collect_records(child, required))
    elif isinstance(value, list):
        for child in value:
            found.extend(_collect_records(child, required))
    return found


def _matches(method: str, path_suffix: str):
    return lambda response: (
        response.request.method == method
        and urlparse(response.url).path.rstrip("/").endswith(path_suffix)
    )


def _load_checklist(page, api_url: str, project_id: str) -> list[dict]:
    response = page.context.request.get(f"{api_url}/api/projects/{project_id}/checklist")
    assert response.status == 200, f"Checklist read returned HTTP {response.status}"
    items = _collect_records(response.json(), {"id", "text", "category", "source", "status"})
    assert items, "GET /api/projects/{id}/checklist returned no documented ChecklistItem records."
    return items


def _find_item(items: list[dict], expected: dict) -> dict:
    matches = [item for item in items if item.get("text") == expected["text"]]
    assert len(matches) == 1, f"Expected one checklist item matching {expected['text']!r}; found {len(matches)}"
    return matches[0]


def test_tracker_parses_comments_tracks_revision_and_keeps_content_open(
    page, guest_session, project_id, base_url, api_url, action_timeout, choose_select_option
):
    """Pasted comments, rule resolution, manual completion, and revision history."""
    assert COMMENTS_PATH.is_file()
    raw_comments = COMMENTS_PATH.read_text(encoding="utf-8")
    expected_item_count = sum(bool(line.strip()) for line in raw_comments.splitlines())
    assert len(EXPECTED_COMMENTS) == expected_item_count

    page.goto(base_url)
    expect(page.get_by_test_id("guest-banner")).to_be_visible()
    comment_input = page.get_by_test_id("paste-comments-input")
    comment_input.fill(raw_comments)
    suffix = f"/projects/{project_id}/comments"
    with page.expect_response(_matches("POST", suffix), timeout=action_timeout) as parse_info:
        page.get_by_test_id("parse-comments-button").click()
    assert 200 <= parse_info.value.status < 300, (
        f"Comment parsing returned HTTP {parse_info.value.status}"
    )

    parsed = parse_info.value.json()
    parsed_items = _collect_records(parsed, {"text", "category", "linked_rule_id"})
    if parsed_items:
        assert len(parsed_items) == expected_item_count
        for expected in EXPECTED_COMMENTS:
            actual = [item for item in parsed_items if item["text"] == expected["text"]]
            assert len(actual) == 1
            assert actual[0]["category"] == expected["category"]
            assert actual[0]["linked_rule_id"] == expected["linked_rule_id"]

    page_items = page.get_by_test_id("checklist-item")
    expect(page_items).to_have_count(expected_item_count)
    items = _load_checklist(page, api_url, project_id)
    assert len(items) == expected_item_count
    for expected in EXPECTED_COMMENTS:
        item = _find_item(items, expected)
        assert item["category"] == expected["category"]
        assert item.get("linked_rule_id") == expected["linked_rule_id"]
        assert item["source"] == "student", "Pasted comments use the documented student source."
        assert item["status"] == "open"

    choose_select_option(page, "profile-select", (PROFILE["name"],))

    # The fixed API contract says an upload creates a revision and runs a check.
    assert REPORT_PATH.is_file()
    upload_suffix = f"/projects/{project_id}/revisions"
    with page.expect_response(_matches("POST", upload_suffix), timeout=action_timeout) as upload_info:
        page.get_by_test_id("check-upload-input").set_input_files(str(REPORT_PATH))
        page.get_by_test_id("run-check-button").click()
    upload = upload_info.value
    assert 200 <= upload.status < 300, f"Revision upload returned HTTP {upload.status}"
    first_revision = upload.json()["revision"]

    # R02 is a documented safe fix. Its passing re-check should resolve only the
    # linked format item; the content item is never automatically resolved.
    fix_suffix = f"/revisions/{first_revision['id']}/fix"
    with page.expect_response(_matches("POST", fix_suffix), timeout=action_timeout) as fix_info:
        page.get_by_test_id("fix-button").click()
    assert 200 <= fix_info.value.status < 300, f"Fix returned HTTP {fix_info.value.status}"
    fix_result = fix_info.value.json()
    assert fix_result["text_unchanged"] is True
    r02 = next(result for result in fix_result["check_run"]["results"] if result["rule_id"] == "R02")
    assert r02["status"] == "pass", "The safe body-font fix should pass R02 on its new revision."

    items_after_fix = _load_checklist(page, api_url, project_id)
    r02_comment = _find_item(items_after_fix, EXPECTED_COMMENTS[1])
    content_comment = _find_item(items_after_fix, EXPECTED_COMMENTS[2])
    assert r02_comment["status"] == "resolved"
    assert r02_comment["resolved_by"] == "rule"
    assert content_comment["status"] == "open", "A formatting pass must not resolve a content comment."

    # Use the specified checklist test ID to complete the content comment manually.
    content_row = page.get_by_test_id("checklist-item").filter(has_text=EXPECTED_COMMENTS[2]["text"])
    expect(content_row).to_be_visible()
    with page.expect_response(
        lambda response: response.request.method == "PATCH"
        and urlparse(response.url).path.rstrip("/").endswith(f"/checklist-items/{content_comment['id']}"),
        timeout=action_timeout,
    ) as tick_info:
        content_row.get_by_test_id("checklist-tick").click()
    assert 200 <= tick_info.value.status < 300, f"Manual checklist tick returned HTTP {tick_info.value.status}"
    manually_completed = _find_item(_load_checklist(page, api_url, project_id), EXPECTED_COMMENTS[2])
    assert manually_completed["status"] == "resolved"
    assert manually_completed["resolved_by"] == "manual"

    revisions_response = page.context.request.get(f"{api_url}/api/projects/{project_id}/revisions")
    assert revisions_response.status == 200, f"Revision history returned HTTP {revisions_response.status}"
    revisions = _collect_records(revisions_response.json(), {"id", "project_id", "number", "source"})
    assert len(revisions) >= 2, "Revision history should contain the upload and its fixed revision."
    assert {revision["number"] for revision in revisions} >= {1, 2}
    assert {revision["source"] for revision in revisions} >= {"upload", "fix"}

