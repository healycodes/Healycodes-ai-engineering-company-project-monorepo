#!/usr/bin/env python3
"""Load the historical support tickets into the incident manager.

Usage (from services/api, so the API's database settings are used):
    uv run python ../../scripts/seed_incidents.py ../../scripts/incidents-nexova.csv

Rows are validated with the same rules as analyze.py. Invalid rows are listed
and skipped. Running it again inserts nothing new: rows are matched by ticket_id.
Customer emails are never stored or printed.
"""

from __future__ import annotations

import argparse
import os
import sys

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(REPO_ROOT, "packages", "shared", "python"))
sys.path.insert(0, os.path.join(REPO_ROOT, "services", "api"))

from incidents.seed import seed_from_csv  # noqa: E402
from incidents.service import summary  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("csv_path", nargs="?", default=os.path.join(REPO_ROOT, "scripts", "incidents-nexova.csv"))
    args = parser.parse_args(argv)
    if not os.path.isfile(args.csv_path):
        print(f"File not found: {args.csv_path}", file=sys.stderr)
        return 1

    report = seed_from_csv(args.csv_path)
    print(f"Rows read ............ {report.read}")
    print(f"Inserted ............. {report.inserted}")
    print(f"Already imported ..... {report.already_there}")
    print(f"Invalid (skipped) .... {len(report.invalid)}")
    for line, ticket, reasons in report.invalid:
        print(f"  line {line}  {ticket}: {reasons}")

    totals = summary()
    print(f"\nIncidents in the manager: {totals.total}")
    print("  by status:   " + ", ".join(f"{k} {v}" for k, v in totals.by_status.items()))
    print("  by category: " + ", ".join(f"{k} {v}" for k, v in totals.by_category.items() if v))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
