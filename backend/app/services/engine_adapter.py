from importlib.util import find_spec

if find_spec("report_engine") is None:
    from app.tests.fakes import (
        RULE_CATALOGUE,
        DocxError,
        check_report,
        fallback_parse_comments,
        fix_report,
        load_profile,
        map_comment_to_rule,
        resolve_items,
        validate_docx,
        validate_profile,
    )

    ENGINE_KIND = "fake"
else:
    from report_engine import (
        RULE_CATALOGUE,
        DocxError,
        check_report,
        fallback_parse_comments,
        fix_report,
        load_profile,
        map_comment_to_rule,
        resolve_items,
        validate_docx,
        validate_profile,
    )

    ENGINE_KIND = "real"





__all__ = [
    "ENGINE_KIND",
    "RULE_CATALOGUE",
    "DocxError",
    "check_report",
    "fallback_parse_comments",
    "fix_report",
    "load_profile",
    "map_comment_to_rule",
    "resolve_items",
    "validate_docx",
    "validate_profile",
]
