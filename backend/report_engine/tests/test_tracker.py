"""Tests for tracker helpers: map_comment_to_rule, fallback_parse_comments, resolve_items."""

from __future__ import annotations

from report_engine import fallback_parse_comments, map_comment_to_rule, resolve_items


def test_map_comment_to_rule_keywords() -> None:
    assert map_comment_to_rule("Left margin is too small for binding") == "R01"
    assert map_comment_to_rule("Please use Times New Roman 12pt font") == "R02"
    assert map_comment_to_rule("Fix line spacing to 1.5") == "R03"
    assert map_comment_to_rule("Use heading styles for chapter titles") == "R04"
    assert map_comment_to_rule("Check section numbers in chapter 2") == "R05"
    assert map_comment_to_rule("Chapter heading case should be uppercase heading") == "R06"
    assert map_comment_to_rule("Add page numbers in footer") == "R07"
    assert map_comment_to_rule("Missing section: add Declaration and Abstract") == "R08"
    assert map_comment_to_rule("Update Table of Contents") == "R09"
    assert map_comment_to_rule("Fix Figure number caption under diagram") == "R10"
    assert map_comment_to_rule("Explain your experimental dataset better") is None
    assert map_comment_to_rule("") is None


def test_fallback_parse_comments_nothing_dropped() -> None:
    long_line = "Explain " + ("methodology " * 60)
    raw = f"""
    - Fix left margin to 3.5 cm

    * Expand literature review with 2025 papers
    1. Add page numbers at bottom center
    2) {long_line}
    """
    items = fallback_parse_comments(raw)
    assert len(items) == 4
    assert items[0] == {
        "text": "Fix left margin to 3.5 cm",
        "category": "format",
        "linked_rule_id": "R01",
    }
    assert items[1] == {
        "text": "Expand literature review with 2025 papers",
        "category": "other",
        "linked_rule_id": None,
    }
    assert items[2]["linked_rule_id"] == "R07"
    assert items[2]["category"] == "format"
    assert len(items[3]["text"]) == 500


def test_resolve_items_logic() -> None:
    items = [
        {"id": "1", "category": "format", "status": "open", "linked_rule_id": "R01", "resolved_by": None},
        {"id": "2", "category": "format", "status": "open", "linked_rule_id": "R02", "resolved_by": None},
        {"id": "3", "category": "format", "status": "resolved", "linked_rule_id": "R03", "resolved_by": "rule"},
        {"id": "4", "category": "format", "status": "resolved", "linked_rule_id": "R03", "resolved_by": "manual"},
        {"id": "5", "category": "content", "status": "open", "linked_rule_id": "R01", "resolved_by": None},
        {"id": "6", "category": "other", "status": "open", "linked_rule_id": None, "resolved_by": None},
    ]
    check_results = [
        {"rule_id": "R01", "status": "pass"},
        {"rule_id": "R02", "status": "cannot_check"},
        {"rule_id": "R03", "status": "fail"},
    ]
    updates = resolve_items(items, check_results)
    assert updates == [
        {"id": "1", "status": "resolved", "resolved_by": "rule"},
        {"id": "3", "status": "open", "resolved_by": None},
    ]
