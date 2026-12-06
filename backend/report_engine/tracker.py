"""Revision-tracker helpers: comment-to-rule dictionary, fallback parser, item resolution."""

from __future__ import annotations

import re
from typing import Any

# Extendable keyword dictionary ordered by rule_id (R01..R10).
# Whole-word, case-insensitive matching is used.
COMMENT_RULE_KEYWORDS: list[tuple[str, tuple[str, ...]]] = [
    ("R01", ("margins", "margin", "left margin", "right margin", "top margin", "bottom margin", "binding")),
    ("R02", ("font", "times new roman", "font size", "typeface", "body font")),
    ("R03", ("spacing", "line spacing", "1.5", "double space", "paragraph spacing")),
    ("R04", ("heading style", "heading styles", "headings", "chapter title not bold", "use heading")),
    ("R05", ("numbering", "chapter number", "section numbers", "section numbering")),
    ("R06", ("heading size", "heading case", "capital", "uppercase heading", "heading format")),
    ("R07", ("page number", "page numbers", "pagination")),
    (
        "R08",
        (
            "certificate",
            "declaration",
            "acknowledgement",
            "acknowledgment",
            "abstract",
            "missing section",
            "add references",
        ),
    ),
    ("R09", ("table of contents", "toc", "contents page")),
    ("R10", ("caption", "captions", "figure number", "table number", "list of figures")),
]

_COMPILED_KEYWORDS: list[tuple[str, list[re.Pattern[str]]]] = [
    (
        rule_id,
        [re.compile(rf"(?<!\w){re.escape(kw)}(?!\w)", re.IGNORECASE) for kw in keywords],
    )
    for rule_id, keywords in COMMENT_RULE_KEYWORDS
]

_BULLET_PREFIX_RE = re.compile(r"^\s*(?:[-*•]+|\d+[.)])\s+")
MAX_COMMENT_LINE_LEN = 500


def map_comment_to_rule(text: str) -> str | None:
    """Map a comment string to the first matching rule_id (R01..R10), or None."""
    if not text or not text.strip():
        return None
    lowered = text.lower()
    for rule_id, patterns in _COMPILED_KEYWORDS:
        if any(pat.search(lowered) for pat in patterns):
            return rule_id
    return None


def fallback_parse_comments(raw_text: str) -> list[dict[str, str | None]]:
    """Deterministic fallback parser: one item per non-empty line, nothing dropped."""
    if not raw_text:
        return []
    items: list[dict[str, str | None]] = []
    for raw_line in raw_text.splitlines():
        cleaned = _BULLET_PREFIX_RE.sub("", raw_line).strip()
        if not cleaned:
            continue
        if len(cleaned) > MAX_COMMENT_LINE_LEN:
            cleaned = cleaned[:MAX_COMMENT_LINE_LEN]
        linked = map_comment_to_rule(cleaned)
        items.append(
            {
                "text": cleaned,
                "category": "format" if linked is not None else "other",
                "linked_rule_id": linked,
            }
        )
    return items


def resolve_items(
    items: list[dict[str, Any]],
    check_results: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Compute checklist status updates from a new check run's results.

    - Rule-linked format items that are 'open' resolve ('resolved'/'rule') ONLY when their rule is 'pass'.
    - Rule-resolved items whose rule later fails or cannot_check are reopened ('open'/None).
    - Items with resolved_by == 'manual' are never touched.
    - Content and other items never auto-resolve.
    """
    status_by_rule = {str(r["rule_id"]): str(r["status"]) for r in check_results}
    updates: list[dict[str, Any]] = []

    for item in items:
        if item.get("resolved_by") == "manual":
            continue
        if item.get("category") != "format":
            continue
        linked = item.get("linked_rule_id")
        if not linked:
            continue

        rule_status = status_by_rule.get(str(linked))
        if rule_status is None:
            continue

        current_status = item.get("status")
        if current_status == "open" and rule_status == "pass":
            updates.append({"id": item["id"], "status": "resolved", "resolved_by": "rule"})
        elif (
            current_status == "resolved"
            and item.get("resolved_by") == "rule"
            and rule_status != "pass"
        ):
            updates.append({"id": item["id"], "status": "open", "resolved_by": None})

    return updates
