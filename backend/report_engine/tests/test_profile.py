"""Tests for Profile loading and validation."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from report_engine import load_profile, validate_profile
from report_engine.tests._builders import SAMPLE_PROFILE


def test_valid_profile_dict_and_file(tmp_path: Path) -> None:
    assert validate_profile(SAMPLE_PROFILE) == []
    prof = load_profile(SAMPLE_PROFILE)
    assert prof.id == "final-year-project"
    assert prof.version == 1

    pf = tmp_path / "profile.json"
    pf.write_text(json.dumps(SAMPLE_PROFILE), encoding="utf-8")
    loaded = load_profile(pf)
    assert loaded.body.font == "Times New Roman"


def test_invalid_profile_reports_all_errors() -> None:
    bad = copy.deepcopy(SAMPLE_PROFILE)
    bad["version"] = 0
    bad["page_numbers"]["position"] = "middle_nowhere"
    bad["headings"]["levels"]["99"] = {"size_pt": 12, "bold": True, "case": "upper"}

    problems = validate_profile(bad)
    assert len(problems) >= 3

    with pytest.raises(ValueError, match="Invalid profile"):
        load_profile(bad)


def test_missing_profile_file(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="not found"):
        load_profile(tmp_path / "missing.json")
