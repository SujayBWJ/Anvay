"""Tests for the report_engine CLI."""

from __future__ import annotations

import json
from pathlib import Path

from report_engine.cli import main
from report_engine.tests._builders import SAMPLE_PROFILE, build_compliant_docx


def test_cli_profile_check_and_fix(tmp_path: Path, capsys: object) -> None:
    prof_path = tmp_path / "profile.json"
    prof_path.write_text(json.dumps(SAMPLE_PROFILE), encoding="utf-8")

    # profile subcommand
    assert main(["profile", str(prof_path)]) == 0

    docx_path = build_compliant_docx(tmp_path / "sample.docx", include_page_num=False)

    # check --json
    assert main(["check", str(docx_path), "--profile", str(prof_path), "--json"]) == 0
    captured = capsys.readouterr()  # type: ignore[attr-defined]
    data = json.loads(captured.out.splitlines()[-1] if False else captured.out[captured.out.index("{") :])
    assert data["summary"]["total"] == 10

    # fix
    out_path = tmp_path / "fixed.docx"
    assert main(["fix", str(docx_path), str(out_path), "--profile", str(prof_path)]) == 0
    assert out_path.exists()


def test_cli_errors_return_exit_1_and_2(tmp_path: Path) -> None:
    prof_path = tmp_path / "profile.json"
    prof_path.write_text(json.dumps(SAMPLE_PROFILE), encoding="utf-8")

    # Missing file -> DocxError -> exit code 1
    assert main(["check", str(tmp_path / "missing.docx"), "--profile", str(prof_path)]) == 1

    # Usage error -> exit code 2
    assert main(["check"]) == 2
