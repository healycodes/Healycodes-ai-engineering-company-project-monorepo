"""Load the historical CSV into the incident manager. Safe to run more than once.

Each CSV row is checked with the same rules as the analyzer. Rows that fail are
reported and skipped. A row whose ticket_id was imported before is skipped too,
so running the seed twice never creates duplicates.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass, field
from pathlib import Path

from incident_analyzer.manager import SeedRowError, csv_row_to_incident
from incidents import service


@dataclass
class SeedReport:
    read: int = 0
    inserted: int = 0
    already_there: int = 0
    invalid: list[tuple[int, str, str]] = field(default_factory=list)  # (line, ticket_id, reasons)


def seed_from_csv(path: str | Path) -> SeedReport:
    report = SeedReport()
    with open(path, newline="", encoding="utf-8") as f:
        for line_no, row in enumerate(csv.DictReader(f), start=2):  # line 1 is the header
            report.read += 1
            ticket_id = (row.get("ticket_id") or "").strip()
            try:
                fields = csv_row_to_incident(row)
            except SeedRowError as exc:
                report.invalid.append((line_no, ticket_id or "(no id)", str(exc)))
                continue
            if service.already_imported(ticket_id):
                report.already_there += 1
                continue
            service.insert_seed(ticket_id, fields)
            report.inserted += 1
    return report
