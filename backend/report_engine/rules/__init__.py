"""Rule implementations R01 through R10."""

from __future__ import annotations

from dataclasses import dataclass

from ..catalogue import RULE_NAMES, SAFE_RULE_IDS


@dataclass
class RuleResult:
    rule_id: str
    status: str  # "pass" | "fail" | "cannot_check"
    location_ref: str | None
    detail: str

    def to_dict(self) -> dict[str, object]:
        return {
            "rule_id": self.rule_id,
            "name": RULE_NAMES[self.rule_id],
            "status": self.status,
            "location_ref": self.location_ref,
            "detail": self.detail,
            "fixable": (self.rule_id in SAFE_RULE_IDS) and (self.status == "fail"),
        }
