"""Versioned report profile schema, loading, and validation."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field, ValidationError, field_validator


class MarginsConfig(BaseModel):
    top: float = Field(..., ge=0.0, le=15.0)
    bottom: float = Field(..., ge=0.0, le=15.0)
    left: float = Field(..., ge=0.0, le=15.0)
    right: float = Field(..., ge=0.0, le=15.0)


class PageConfig(BaseModel):
    size: str = Field(..., min_length=1)
    margins_cm: MarginsConfig


class BodyConfig(BaseModel):
    font: str = Field(..., min_length=1)
    size_pt: float = Field(..., gt=0.0, le=72.0)
    line_spacing: float = Field(..., gt=0.0, le=5.0)
    space_after_pt: float = Field(..., ge=0.0, le=72.0)


class HeadingLevelConfig(BaseModel):
    size_pt: float = Field(..., gt=0.0, le=72.0)
    bold: bool
    case: Literal["upper", "title", "sentence"]


class HeadingsConfig(BaseModel):
    numbering: str = Field(..., min_length=1)
    levels: dict[str, HeadingLevelConfig]

    @field_validator("levels")
    @classmethod
    def _validate_level_keys(
        cls, value: dict[str, HeadingLevelConfig]
    ) -> dict[str, HeadingLevelConfig]:
        if not value:
            raise ValueError("headings.levels must define at least one heading level")
        for key in value:
            if not key.isdigit() or not (1 <= int(key) <= 9):
                raise ValueError(f"Heading level key must be '1'..'9', got {key!r}")
        return value


class PageNumbersConfig(BaseModel):
    required: bool
    position: Literal[
        "footer_left",
        "footer_center",
        "footer_right",
        "header_left",
        "header_center",
        "header_right",
    ]


class TocConfig(BaseModel):
    required: bool
    as_field: bool


class CaptionsConfig(BaseModel):
    figure: str = Field(..., min_length=1)
    table: str = Field(..., min_length=1)


class Profile(BaseModel):
    """Canonical report profile configuration."""

    id: str = Field(..., min_length=1)
    name: str = Field(..., min_length=1)
    version: int = Field(..., ge=1)
    page: PageConfig
    body: BodyConfig
    headings: HeadingsConfig
    page_numbers: PageNumbersConfig
    toc: TocConfig
    captions: CaptionsConfig
    required_sections: list[str] = Field(default_factory=list)


def _format_validation_errors(exc: ValidationError) -> list[str]:
    problems: list[str] = []
    for err in exc.errors():
        loc = ".".join(str(part) for part in err.get("loc", ()))
        msg = err.get("msg", "Invalid value")
        problems.append(f"{loc}: {msg}" if loc else msg)
    return problems


def validate_profile(data: dict[str, Any]) -> list[str]:
    """Validate a profile dictionary and return a list of human-readable problems."""
    if not isinstance(data, dict):
        return ["Profile must be a JSON object (dict)."]
    try:
        Profile.model_validate(data)
    except ValidationError as exc:
        return _format_validation_errors(exc)
    return []


def load_profile(dict_or_path: dict[str, Any] | str | Path) -> Profile:
    """Load and validate a Profile from a dict or JSON file path."""
    if isinstance(dict_or_path, Profile):
        return dict_or_path

    if isinstance(dict_or_path, (str, Path)):
        path = Path(dict_or_path)
        if not path.exists():
            raise ValueError(f"Profile file not found: {path}")
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise ValueError(f"Invalid JSON in profile file {path}: {exc}") from exc
    elif isinstance(dict_or_path, dict):
        data = dict_or_path
    else:
        raise ValueError(f"Expected dict or file path, got {type(dict_or_path).__name__}")  # noqa: TRY004

    problems = validate_profile(data)
    if problems:
        raise ValueError("Invalid profile:\n- " + "\n- ".join(problems))
    return Profile.model_validate(data)
