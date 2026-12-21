#!/usr/bin/env python3
"""Nexova support-ticket analysis (Phase 1 script).

Usage:
    python analyze.py incidents-nexova.csv

Validates every record against the rules in
incidents-analysis/nexova-BRIEFING.md, prints a summary and optionally
exports it to results.csv (one metric per row). Customer emails are never
printed or exported.

The validation and metric logic lives in packages/incident-analyzer and is
shared with the backend API, so both always give the same numbers.
"""

from __future__ import annotations

import argparse
import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "packages", "incident-analyzer"))

from incident_analyzer import (  # noqa: E402
    COMPANY_NAME,
    RULE_LABELS,
    SCORE_LABELS,
    AnalysisResult,
    IncidentFileError,
    analyze_file,
    results_csv,
)

WIDTH = 60
VALUE_COLUMN = 40  # every value ends at this column


def line(prefix: str, label: str, value: object, suffix: str = "") -> str:
    """Dotted, right-aligned row: '  ├─ TECHNICAL ........ 28  (29.2%)'."""
    value = str(value)
    dots = max(VALUE_COLUMN - len(prefix) - len(label) - len(value) - 2, 3)
    return f"{prefix}{label} {'.' * dots} {value}{suffix}"


def branches(items: list[tuple[str, object, str]]) -> list[str]:
    out = []
    for i, (label, value, suffix) in enumerate(items):
        prefix = "  └─ " if i == len(items) - 1 else "  ├─ "
        out.append(line(prefix, label, value, suffix))
    return out


def render(result: AnalysisResult) -> str:
    rows: list[str] = [
        "=" * WIDTH,
        f"  {COMPANY_NAME.upper()} — SUPPORT TICKET ANALYSIS",
        f"  Source file: {result.source_name}",
        "=" * WIDTH,
        "",
        line("", "TOTAL RECORDS IN FILE", result.total_records),
        *branches([
            ("Valid records", result.valid_records, ""),
            ("Invalid / incomplete", result.invalid_records, ""),
        ]),
        "",
        "INVALID RECORDS BREAKDOWN",
    ]
    if result.invalid_by_rule:
        rows += branches([(RULE_LABELS[r], n, "") for r, n in result.invalid_by_rule.items()])
        rows.append("  Affected tickets: " + ", ".join(
            f"{d.ticket_id} (row {d.row_number})" for d in result.invalid_details))
    else:
        rows.append("  No invalid records found.")

    rows += ["", "BREAKDOWN BY CATEGORY (valid records)"]
    rows += branches([(c, n, f"  ({result.percent(n):.1f}%)") for c, n in result.by_category.items()])
    rows += ["", "BREAKDOWN BY STATUS (valid records)"]
    rows += branches([(s, n, f"  ({result.percent(n):.1f}%)") for s, n in result.by_status.items()])

    rows += ["", "SATISFACTION INDEX (closed tickets)",
             f"  Scored tickets: {result.closed_scored} of {result.closed_total}"]
    if result.average_satisfaction is None:
        rows.append("  Average score: n/a (no scored closed tickets)")
    else:
        rows.append(f"  Average score: {result.average_satisfaction:.2f} / 5.00")
    rows += branches([(f"Score {s} ({SCORE_LABELS[s]})", n, "")
                      for s, n in result.score_distribution.items()])
    rows += ["", "=" * WIDTH]
    return "\n".join(rows)


def ask_export() -> bool:
    while True:
        try:
            answer = input("Export results to CSV? [y / n]: ").strip().lower()
        except EOFError:
            return False
        if answer in ("y", "yes"):
            return True
        if answer in ("n", "no"):
            return False
        print("Please answer y or n.")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Analyse a Nexova support-ticket CSV export.")
    parser.add_argument("csv_path", help="path to the incidents CSV, e.g. incidents-nexova.csv")
    parser.add_argument("-o", "--output", default="results.csv",
                        help="where to save the export (default: results.csv)")
    args = parser.parse_args(argv)

    if not os.path.isfile(args.csv_path):
        print(f"Error: file not found: {args.csv_path}", file=sys.stderr)
        return 1
    try:
        result = analyze_file(args.csv_path)
    except IncidentFileError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1

    print(render(result))
    if ask_export():
        with open(args.output, "w", encoding="utf-8", newline="") as handle:
            handle.write(results_csv(result))
        print(f"Results saved to {args.output}")
    else:
        print("Export skipped.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
