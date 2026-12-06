"""Fixed rule catalogue and comparison tolerances for the ANVAY report engine."""

from __future__ import annotations

# Comparison tolerances (single source of truth)
MARGIN_TOL_CM: float = 0.05
FONT_SIZE_TOL_PT: float = 0.1
LINE_SPACING_TOL: float = 0.05
SPACE_AFTER_TOL_PT: float = 0.5

RULE_CATALOGUE: list[dict[str, object]] = [
    {"rule_id": "R01", "name": "Margins", "safe": True},
    {"rule_id": "R02", "name": "Body font", "safe": True},
    {"rule_id": "R03", "name": "Spacing", "safe": True},
    {"rule_id": "R04", "name": "Heading styles", "safe": False},
    {"rule_id": "R05", "name": "Heading numbering", "safe": False},
    {"rule_id": "R06", "name": "Heading format", "safe": True},
    {"rule_id": "R07", "name": "Page numbers", "safe": True},
    {"rule_id": "R08", "name": "Required sections", "safe": False},
    {"rule_id": "R09", "name": "Table of contents", "safe": True},
    {"rule_id": "R10", "name": "Captions", "safe": False},
]

SAFE_RULE_IDS: frozenset[str] = frozenset(
    str(item["rule_id"]) for item in RULE_CATALOGUE if item["safe"]
)

RULE_NAMES: dict[str, str] = {
    str(item["rule_id"]): str(item["name"]) for item in RULE_CATALOGUE
}
