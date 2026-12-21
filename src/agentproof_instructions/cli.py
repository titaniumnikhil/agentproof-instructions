"""Command-line interface. Scan data is written only to stdout."""

from __future__ import annotations

import argparse
import json
import sys
import unicodedata
from importlib.metadata import version
from pathlib import Path

from .model import Report, ScanError
from .scan import scan


def printable(value: str) -> str:
    return "".join(
        c
        if not unicodedata.category(c).startswith("C") and c not in "\u2028\u2029"
        else ascii(c)[1:-1]
        for c in value
    )


def render(report: Report) -> str:
    lines = [f"Checked {len(report.files)} instruction file(s)."]
    if report.source:
        lines.append(f"Git commit {report.source['commit']}")
    for f in report.findings:
        label = f"{f.severity.upper()} [{f.rule}, {f.confidence}] {f.file}:{f.line}"
        evidence = f" (see {f.related_file}" if f.related_file else ""
        if evidence:
            evidence += f":{f.related_line})" if f.related_line else ")"
        lines.append(printable(f"{label}  {f.message}{evidence}"))
        lines.append(printable(f"  {f.advice}"))
    lines.append(f"{len(report.findings)} finding(s).")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="agentproof-instructions",
        description="Check AI coding instructions against a local checkout.",
    )
    parser.add_argument("--version", action="version", version=version("agentproof-instructions"))
    commands = parser.add_subparsers(dest="command", required=True)
    check = commands.add_parser("check", help="Scan a repository directory.")
    check.add_argument("directory", type=Path, nargs="?", default=Path("."))
    check.add_argument("--format", choices=["text", "json"], default="text")
    check.add_argument("--strict", action="store_true", help="Also fail on warnings.")
    check.add_argument(
        "--revision", metavar="COMMIT", help="Scan one immutable Git commit snapshot."
    )
    args = parser.parse_args(argv)
    try:
        report, _ = scan(args.directory, revision=args.revision)
    except (ScanError, OSError, RecursionError) as exc:
        message = (
            str(exc) if isinstance(exc, ScanError) else "Input could not be safely read or parsed."
        )
        if args.format == "json":
            print(json.dumps({"schema_version": 1, "error": message}))
        else:
            print(f"Scan incomplete. {printable(message)}", file=sys.stderr)
        return 2
    print(json.dumps(report.json_data(), indent=2) if args.format == "json" else render(report))
    return int(any(args.strict or f.severity == "error" for f in report.findings))


if __name__ == "__main__":
    raise SystemExit(main())
