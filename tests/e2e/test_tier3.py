from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from playwright.sync_api import expect

ROOT = Path(__file__).resolve().parents[2]
FEATURE_KEYS = ("f4_insights", "f5_drafting", "f7_contribute")
RESOURCES = json.loads((ROOT / "seed" / "resources.json").read_text(encoding="utf-8"))
QUESTIONS = json.loads((ROOT / "seed" / "pyq_questions.json").read_text(encoding="utf-8"))


def _feature_flags(page, api_url: str) -> dict:
    response = page.context.request.get(f"{api_url}/api/features")
    assert response.status == 200, f"GET /api/features returned HTTP {response.status}"
    flags = response.json()
    for key in FEATURE_KEYS:
        assert key in flags and isinstance(flags[key], bool), (
            f"GET /api/features must provide boolean {key}; got {flags!r}"
        )
    return flags


def _require_live_or_report_roadmap(page, base_url: str, flags: dict, key: str) -> None:
    if flags[key]:
        return
    page.goto(base_url)
    badge = page.get_by_test_id("roadmap-badge").first
    expect(badge).to_be_visible()
    pytest.skip(
        f"BLOCKED: {key} is reported unavailable and a Roadmap badge is visible, but §7.7 has no "
        "feature-specific action test ID to verify every related action is disabled."
    )


def _reviewed_seed_pairs(subject_id: str) -> set[tuple[str, int | str]]:
    resource_subject = {resource["id"]: resource["subject_id"] for resource in RESOURCES}
    return {
        (question["resource_id"], question["page_ref"])
        for question in QUESTIONS
        if question["review_status"] == "reviewed"
        and resource_subject.get(question["resource_id"]) == subject_id
    }


def _revision_ids(value) -> set[str]:
    ids: set[str] = set()
    if isinstance(value, dict):
        if {"id", "project_id", "number", "source"}.issubset(value):
            ids.add(value["id"])
        for item in value.values():
            ids.update(_revision_ids(item))
    elif isinstance(value, list):
        for item in value:
            ids.update(_revision_ids(item))
    return ids


@pytest.mark.parametrize("feature_key", FEATURE_KEYS, ids=("F4-insights", "F5-drafting", "F7-contribute"))
def test_tier3_feature_flag_is_documented_and_not_half_live(page, api_url, base_url, feature_key):
    """Flags are the documented switch between a tested feature and Roadmap state."""
    flags = _feature_flags(page, api_url)
    assert isinstance(flags[feature_key], bool)
    if not flags[feature_key]:
        _require_live_or_report_roadmap(page, base_url, flags, feature_key)


def test_f4_insights_are_reviewed_and_source_linked(page, api_url, base_url):
    flags = _feature_flags(page, api_url)
    _require_live_or_report_roadmap(page, base_url, flags, "f4_insights")

    resource_subject = {resource["id"]: resource["subject_id"] for resource in RESOURCES}
    subject_ids = sorted({
        resource_subject[question["resource_id"]]
        for question in QUESTIONS
        if question["review_status"] == "reviewed"
        and question["resource_id"] in resource_subject
    })
    assert subject_ids, "The seed should provide reviewed questions for F4 subjects."
    for subject_id in subject_ids:
        response = page.context.request.get(f"{api_url}/api/subjects/{subject_id}/insights")
        assert response.status == 200, f"Insights for {subject_id} returned HTTP {response.status}"
        insights = response.json()
        assert insights["subject_id"] == subject_id
        assert isinstance(insights["papers_analysed"], int)
        assert isinstance(insights["years"], list)
        assert isinstance(insights["matrix"], list) and insights["matrix"]
        assert re.match(
            r"^Based on \d+ papers; not a prediction of future exams\.", insights["note"]
        ), f"Insights must carry the documented non-prediction note: {insights['note']!r}"

        reviewed_pairs = _reviewed_seed_pairs(subject_id)
        for cell in insights["matrix"]:
            sources = cell["sources"]
            assert sources, f"Insight cell {cell!r} has no paper/page evidence."
            for source in sources:
                assert {"resource_id", "resource_title", "page_ref", "question_id"}.issubset(source)
                assert (source["resource_id"], source["page_ref"]) in reviewed_pairs, (
                    f"Insight cites an unreviewed or unknown question source: {source!r}"
                )


def test_f5_draft_is_labelled_and_does_not_create_a_report_revision(
    page, api_url, request
):
    flags = _feature_flags(page, api_url)
    if not flags["f5_drafting"]:
        pytest.skip("BLOCKED: F5 is unavailable; the feature-flag test checks its Roadmap state.")

    # The project_id fixture intentionally blocks until Part 2/3 supplies the
    # actual project-creation request/UI contract. No guessed payload is used.
    project_id = request.getfixturevalue("project_id")
    revisions_url = f"{api_url}/api/projects/{project_id}/revisions"
    before_response = page.context.request.get(revisions_url)
    assert before_response.status == 200
    before_ids = _revision_ids(before_response.json())

    supplied_notes = "The prototype used a hash index to reduce repeated record lookups."
    response = page.context.request.post(
        f"{api_url}/api/projects/{project_id}/drafts",
        data={"section_key": "abstract", "input_text": supplied_notes},
    )
    assert 200 <= response.status < 300, f"Draft request returned HTTP {response.status}"
    draft = response.json()
    assert draft["section_key"] == "abstract"
    assert draft["input_text"] == supplied_notes
    assert draft["label"] == "AI draft"
    assert draft["output_text"].strip()

    after_response = page.context.request.get(revisions_url)
    assert after_response.status == 200
    assert _revision_ids(after_response.json()) == before_ids, (
        "Draft generation must not insert draft text into a report or create a report revision."
    )


def test_f7_contribution_and_moderation_require_real_role_contract(page, api_url, base_url):
    flags = _feature_flags(page, api_url)
    if not flags["f7_contribute"]:
        _require_live_or_report_roadmap(page, base_url, flags, "f7_contribute")
    pytest.skip(
        "BLOCKED: F7 is enabled but the inspected source/workspace has no real student/admin sessions, "
        "no contribution upload metadata request shape, and no contribution control test ID. "
        "Moderation IDs alone cannot prove the full contribution and audit journey."
    )
