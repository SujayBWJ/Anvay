import shutil
from pathlib import Path
from typing import Any

RULE_CATALOGUE = {
    "R01": "Margins",
    "R02": "Body font",
    "R03": "Spacing",
    "R04": "Heading styles",
    "R05": "Heading numbering",
    "R06": "Heading format",
    "R07": "Page numbers",
    "R08": "Required sections",
    "R09": "Table of contents",
    "R10": "Captions",
}

_FIXABLE_RULES = {"R01", "R02", "R03", "R06", "R07", "R09"}
_COMMENT_RULE_KEYWORDS = {
    "R01": ("margin",),
    "R02": ("font", "typeface"),
    "R03": ("spacing", "line space"),
    "R04": ("heading style", "heading styles"),
    "R05": ("numbering",),
    "R06": ("heading format",),
    "R07": ("page number", "page-number"),
    "R08": ("required section",),
    "R09": ("table of contents", "toc"),
    "R10": ("caption",),
}


class DocxError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def validate_docx(path: str | Path) -> None:
    if not Path(path).is_file():
        raise DocxError("corrupted", "The document could not be read.")


def load_profile(dict_or_path: dict[str, Any] | str | Path) -> dict[str, Any]:
    if isinstance(dict_or_path, dict):
        return dict_or_path

    import json

    with Path(dict_or_path).open(encoding="utf-8") as profile_file:
        profile = json.load(profile_file)
    if not isinstance(profile, dict):
        raise TypeError("The report profile must be a JSON object.")
    return profile


def validate_profile(profile: dict[str, Any]) -> list[str]:
    if not isinstance(profile, dict):
        return ["The report profile must be an object."]
    return []


def check_report(path: str | Path, profile: dict[str, Any]) -> dict[str, Any]:
    validate_docx(path)
    statuses = (
        "fail",
        "pass",
        "cannot_check",
        "fail",
        "pass",
        "fail",
        "pass",
        "cannot_check",
        "pass",
        "pass",
    )
    results = [
        {
            "rule_id": rule_id,
            "name": RULE_CATALOGUE[rule_id],
            "status": status,
            "location_ref": None if status == "pass" else f"Paragraph {index + 1}",
            "detail": f"Fake engine result for {RULE_CATALOGUE[rule_id]}.",
            "fixable": status == "fail" and rule_id in _FIXABLE_RULES,
        }
        for index, (rule_id, status) in enumerate(zip(RULE_CATALOGUE, statuses, strict=True))
    ]
    summary = {
        status: sum(result["status"] == status for result in results)
        for status in ("pass", "fail", "cannot_check")
    }
    return {
        "profile_id": str(profile.get("id", "fake-profile")),
        "profile_version": int(profile.get("version", 1)),
        "summary": {**summary, "total": len(results)},
        "warnings": [],
        "results": results,
    }


def fix_report(
    src_path: str | Path,
    dst_path: str | Path,
    profile: dict[str, Any],
    check: dict[str, Any] | None = None,
) -> dict[str, Any]:
    source = Path(src_path).resolve()
    destination = Path(dst_path).resolve()
    if source == destination:
        raise ValueError("The fake fixer must write to a separate destination.")
    validate_docx(source)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(source, destination)
    return {
        "applied": [
            {
                "rule_id": "R01",
                "change": "Set page margins.",
                "before": "left 2.54 cm",
                "after": "left 3.5 cm",
            },
            {
                "rule_id": "R02",
                "change": "Set body font.",
                "before": "Arial 11 pt",
                "after": "Times New Roman 12 pt",
            },
        ],
        "skipped": [],
        "text_unchanged": source.read_bytes() == destination.read_bytes(),
    }


def map_comment_to_rule(text: str) -> str | None:
    normalized = text.casefold()
    for rule_id, keywords in _COMMENT_RULE_KEYWORDS.items():
        if any(keyword in normalized for keyword in keywords):
            return rule_id
    return None


def fallback_parse_comments(raw_text: str) -> list[dict[str, Any]]:
    items = []
    for line in raw_text.splitlines():
        text = line.strip()
        if text:
            linked_rule_id = map_comment_to_rule(text)
            items.append(
                {
                    "text": text,
                    "category": "format" if linked_rule_id else "other",
                    "linked_rule_id": linked_rule_id,
                }
            )
    return items


def resolve_items(
    items: list[dict[str, Any]], check_results: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    statuses = {result["rule_id"]: result["status"] for result in check_results}
    changes = []
    for item in items:
        if item.get("category") in {"content", "other"} or not item.get("linked_rule_id"):
            continue
        if item.get("resolved_by") == "manual":
            continue
        rule_status = statuses.get(item["linked_rule_id"])
        if rule_status == "pass" and item.get("status") != "resolved":
            changes.append(
                {"id": item["id"], "status": "resolved", "resolved_by": "rule"}
            )
        elif rule_status == "fail" and item.get("resolved_by") == "rule":
            changes.append(
                {"id": item["id"], "status": "open", "resolved_by": None}
            )
    return changes
