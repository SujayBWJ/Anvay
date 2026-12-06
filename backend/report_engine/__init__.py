"""ANVAY Report Engine — deterministic DOCX format checker, safe fixer, and tracker helpers."""

from __future__ import annotations

from .catalogue import RULE_CATALOGUE
from .checker import check_report
from .errors import DocxError
from .fixer import fix_report
from .profile import Profile, load_profile, validate_profile
from .tracker import fallback_parse_comments, map_comment_to_rule, resolve_items
from .validate import validate_docx

__all__ = [
    "RULE_CATALOGUE",
    "DocxError",
    "Profile",
    "check_report",
    "fallback_parse_comments",
    "fix_report",
    "load_profile",
    "map_comment_to_rule",
    "resolve_items",
    "validate_docx",
    "validate_profile",
]
