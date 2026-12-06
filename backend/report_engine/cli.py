"""Command-line interface for the ANVAY report engine."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .checker import check_report
from .errors import DocxError
from .fixer import fix_report
from .profile import load_profile


def _print_check_table(report: dict[str, object]) -> None:
    summary = report["summary"]
    assert isinstance(summary, dict)
    print(
        f"Profile: {report['profile_id']} v{report['profile_version']} | "
        f"Pass: {summary['pass']}  Fail: {summary['fail']}  "
        f"Cannot check: {summary['cannot_check']}  Total: {summary['total']}"
    )
    warnings = report.get("warnings") or []
    if isinstance(warnings, list):
        for w in warnings:
            print(f"WARNING: {w}")
    print("-" * 88)
    print(f"{'Rule':<5} {'Name':<20} {'Status':<13} {'Fixable':<8} Detail")
    print("-" * 88)
    results = report["results"]
    assert isinstance(results, list)
    for row in results:
        fix_str = "yes" if row["fixable"] else "no"
        print(
            f"{row['rule_id']:<5} {row['name']:<20} {row['status']:<13} {fix_str:<8} {row['detail']}"
        )
    print("-" * 88)
    print("Note: Passing checks are advisory and are not guide approval.")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m report_engine",
        description="ANVAY deterministic DOCX report checker and safe fixer.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_check = sub.add_parser("check", help="Check a DOCX report against a profile.")
    p_check.add_argument("file", help="Path to the .docx file.")
    p_check.add_argument("--profile", required=True, help="Path to the profile JSON file.")
    p_check.add_argument("--json", action="store_true", dest="as_json", help="Output raw JSON.")

    p_fix = sub.add_parser("fix", help="Apply safe formatting fixes to a copy of a DOCX report.")
    p_fix.add_argument("src", help="Path to the input .docx file.")
    p_fix.add_argument("dst", help="Path to write the fixed .docx file.")
    p_fix.add_argument("--profile", required=True, help="Path to the profile JSON file.")
    p_fix.add_argument("--json", action="store_true", dest="as_json", help="Output raw JSON.")

    p_prof = sub.add_parser("profile", help="Validate a report profile JSON file.")
    p_prof.add_argument("file", help="Path to the profile JSON file.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code) if isinstance(exc.code, int) else 2

    try:
        if args.command == "profile":
            prof = load_profile(Path(args.file))
            print(f"Valid profile: {prof.id} v{prof.version} ({prof.name})")
            return 0

        if args.command == "check":
            report = check_report(args.file, args.profile)
            if args.as_json:
                print(json.dumps(report, indent=2))
            else:
                _print_check_table(report)
            return 0

        if args.command == "fix":
            res = fix_report(args.src, args.dst, args.profile)
            if args.as_json:
                print(json.dumps(res, indent=2))
            else:
                print(f"Fixed file written to: {args.dst}")
                print(f"Text unchanged: {res['text_unchanged']}")
                if res["applied"]:
                    print("Applied changes:")
                    for item in res["applied"]:
                        print(
                            f"  [{item['rule_id']}] {item['change']} "
                            f"(before: {item['before']} -> after: {item['after']})"
                        )
                else:
                    print("No safe fixes needed.")
                if res["skipped"]:
                    print("Skipped:")
                    for item in res["skipped"]:
                        print(f"  [{item['rule_id']}] {item['reason']}")
            return 0
    except DocxError as exc:
        print(f"Error [{exc.code}]: {exc.message}", file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
