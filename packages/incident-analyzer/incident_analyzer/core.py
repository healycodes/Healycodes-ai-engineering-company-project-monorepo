"""Validation and metrics for Nexova support-ticket exports.

This module is the single source of truth for the incident analysis. It is
used by both the command-line script (``scripts/analyze.py``) and the backend
API (``services/api``), so the numbers are always computed the same way.

Rules, field names, categories and statuses come from
``incidents-analysis/nexova-BRIEFING.md``.

Privacy: ``customer_email`` is only ever checked, never copied into any
result, message or export.
"""

from __future__ import annotations

import csv
import io
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Iterable

COMPANY_NAME = "Nexova"

REQUIRED_COLUMNS = (
    "ticket_id",
    "date",
    "client_company",
    "category",
    "description",
    "agent_id",
    "status",
    "customer_email",
    "satisfaction_score",
)

CATEGORIES = ("TECHNICAL", "BILLING", "ACCESS", "HR_QUERY", "COMPLAINT")
STATUSES = ("OPEN", "CLOSED", "DISCARDED")
SCORES = (1, 2, 3, 4, 5)
SCORE_LABELS = {
    1: "Very dissatisfied",
    2: "Dissatisfied",
    3: "Neutral",
    4: "Satisfied",
    5: "Very satisfied",
}

AGENT_ID_PATTERN = re.compile(r"^AGT-\d{2}$")
MIN_DESCRIPTION_LENGTH = 5

# Invalid-record rules, in the order the BRIEFING lists them.
RULE_MISSING_CLIENT = "missing_client_company"
RULE_INVALID_CATEGORY = "invalid_category"
RULE_EMPTY_DESCRIPTION = "empty_description"
RULE_INVALID_AGENT = "invalid_agent_id"
RULE_INVALID_EMAIL = "invalid_email"
RULE_INVALID_STATUS = "invalid_status"
RULE_CLOSED_NO_SCORE = "closed_without_score"
RULE_SCORE_OUT_OF_RANGE = "score_out_of_range"

RULE_LABELS = {
    RULE_MISSING_CLIENT: "Missing client_company",
    RULE_INVALID_CATEGORY: "Invalid or missing category",
    RULE_EMPTY_DESCRIPTION: "Empty or too short description",
    RULE_INVALID_AGENT: "Invalid or missing agent_id",
    RULE_INVALID_EMAIL: "Invalid or missing email",
    RULE_INVALID_STATUS: "Invalid or missing status",
    RULE_CLOSED_NO_SCORE: "Closed ticket, no score",
    RULE_SCORE_OUT_OF_RANGE: "Satisfaction score out of range",
}


class IncidentFileError(ValueError):
    """The uploaded or given file cannot be analysed (empty, wrong format...)."""


@dataclass
class InvalidRecord:
    row_number: int  # 1-based data row (the header is not counted)
    ticket_id: str
    rules: list[str]


@dataclass
class AnalysisResult:
    source_name: str
    total_records: int = 0
    valid_records: int = 0
    invalid_records: int = 0
    invalid_by_rule: dict[str, int] = field(default_factory=dict)
    invalid_details: list[InvalidRecord] = field(default_factory=list)
    by_category: dict[str, int] = field(default_factory=dict)
    by_status: dict[str, int] = field(default_factory=dict)
    closed_total: int = 0
    closed_scored: int = 0
    score_distribution: dict[int, int] = field(default_factory=dict)
    average_satisfaction: float | None = None

    def percent(self, count: int) -> float:
        """Share of the valid records, rounded to one decimal."""
        if not self.valid_records:
            return 0.0
        return round(count * 100 / self.valid_records, 1)

    def to_dict(self) -> dict:
        """JSON-friendly summary. Contains no customer data."""
        return {
            "company": COMPANY_NAME,
            "source_file": self.source_name,
            "totals": {
                "total_records": self.total_records,
                "valid_records": self.valid_records,
                "invalid_records": self.invalid_records,
            },
            "invalid_by_rule": [
                {"rule": rule, "label": RULE_LABELS[rule], "count": count}
                for rule, count in self.invalid_by_rule.items()
            ],
            "invalid_details": [
                {"row": r.row_number, "ticket_id": r.ticket_id,
                 "rules": [RULE_LABELS[x] for x in r.rules]}
                for r in self.invalid_details
            ],
            "by_category": [
                {"category": c, "count": n, "percent": self.percent(n)}
                for c, n in self.by_category.items()
            ],
            "by_status": [
                {"status": s, "count": n, "percent": self.percent(n)}
                for s, n in self.by_status.items()
            ],
            "satisfaction": {
                "closed_tickets": self.closed_total,
                "scored_tickets": self.closed_scored,
                "average": self.average_satisfaction,
                "distribution": [
                    {"score": s, "label": SCORE_LABELS[s], "count": n}
                    for s, n in self.score_distribution.items()
                ],
            },
        }


def _parse_score(raw: str) -> int | None | str:
    """Return the int score, None when empty, or "bad" when not an integer."""
    raw = raw.strip()
    if not raw:
        return None
    try:
        value = float(raw)
    except ValueError:
        return "bad"
    if not value.is_integer():
        return "bad"
    return int(value)


def validate_row(row: dict[str, str]) -> list[str]:
    """Return the list of broken rules for one record (empty list = valid)."""
    get = lambda key: (row.get(key) or "").strip()  # noqa: E731
    rules: list[str] = []

    if not get("client_company"):
        rules.append(RULE_MISSING_CLIENT)
    if get("category") not in CATEGORIES:
        rules.append(RULE_INVALID_CATEGORY)
    if len(get("description")) < MIN_DESCRIPTION_LENGTH:
        rules.append(RULE_EMPTY_DESCRIPTION)
    if not AGENT_ID_PATTERN.match(get("agent_id")):
        rules.append(RULE_INVALID_AGENT)
    if "@" not in get("customer_email"):
        rules.append(RULE_INVALID_EMAIL)

    status = get("status")
    if status not in STATUSES:
        rules.append(RULE_INVALID_STATUS)

    score = _parse_score(get("satisfaction_score"))
    if score is None:
        if status == "CLOSED":
            rules.append(RULE_CLOSED_NO_SCORE)
    elif score == "bad" or score not in SCORES:
        rules.append(RULE_SCORE_OUT_OF_RANGE)

    return rules


def analyze_rows(rows: Iterable[dict[str, str]], source_name: str) -> AnalysisResult:
    """Validate every record and compute the metrics on the valid ones."""
    result = AnalysisResult(source_name=source_name)
    rule_counter: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    statuses: Counter[str] = Counter()
    scores: Counter[int] = Counter()

    for index, row in enumerate(rows, start=1):
        result.total_records += 1
        broken = validate_row(row)
        if broken:
            result.invalid_records += 1
            rule_counter.update(broken)
            result.invalid_details.append(
                InvalidRecord(index, (row.get("ticket_id") or "").strip() or "(no id)", broken)
            )
            continue

        result.valid_records += 1
        category = row["category"].strip()
        status = row["status"].strip()
        categories[category] += 1
        statuses[status] += 1
        if status == "CLOSED":
            result.closed_total += 1
            score = _parse_score(row.get("satisfaction_score") or "")
            if isinstance(score, int):
                result.closed_scored += 1
                scores[score] += 1

    result.invalid_by_rule = {r: rule_counter[r] for r in RULE_LABELS if rule_counter[r]}
    result.by_category = {c: categories[c] for c in CATEGORIES}
    result.by_status = {s: statuses[s] for s in STATUSES}
    result.score_distribution = {s: scores[s] for s in SCORES}
    if result.closed_scored:
        total = sum(score * count for score, count in scores.items())
        result.average_satisfaction = round(total / result.closed_scored, 2)
    return result


def analyze_text(text: str, source_name: str) -> AnalysisResult:
    """Analyse CSV content given as text. Raises IncidentFileError if unusable."""
    text = text.lstrip("\ufeff")
    if not text.strip():
        raise IncidentFileError("The file is empty.")

    reader = csv.DictReader(io.StringIO(text))
    header = [h.strip() for h in (reader.fieldnames or [])]
    missing = [c for c in REQUIRED_COLUMNS if c not in header]
    if missing:
        raise IncidentFileError(
            "The file is not a Nexova ticket export. Missing columns: " + ", ".join(missing)
        )
    reader.fieldnames = header

    result = analyze_rows(reader, source_name)
    if result.total_records == 0:
        raise IncidentFileError("The file has a header but no ticket records.")
    return result


def analyze_bytes(data: bytes, source_name: str) -> AnalysisResult:
    """Analyse raw uploaded bytes (expected UTF-8)."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise IncidentFileError("The file must be a UTF-8 encoded CSV.") from exc
    return analyze_text(text, source_name)


def analyze_file(path: str) -> AnalysisResult:
    """Analyse a CSV on disk."""
    import os

    with open(path, "rb") as handle:
        data = handle.read()
    return analyze_bytes(data, os.path.basename(path))


def results_rows(result: AnalysisResult) -> list[tuple[str, str, str]]:
    """One metric per row: (section, metric, value). No customer data."""
    rows: list[tuple[str, str, str]] = [
        ("totals", "total_records", str(result.total_records)),
        ("totals", "valid_records", str(result.valid_records)),
        ("totals", "invalid_records", str(result.invalid_records)),
    ]
    for rule, count in result.invalid_by_rule.items():
        rows.append(("invalid_records", RULE_LABELS[rule], str(count)))
    for category, count in result.by_category.items():
        rows.append(("category", category, str(count)))
        rows.append(("category_percent", category, f"{result.percent(count):.1f}"))
    for status, count in result.by_status.items():
        rows.append(("status", status, str(count)))
        rows.append(("status_percent", status, f"{result.percent(count):.1f}"))
    rows.append(("satisfaction", "closed_tickets", str(result.closed_total)))
    rows.append(("satisfaction", "scored_tickets", str(result.closed_scored)))
    avg = result.average_satisfaction
    rows.append(("satisfaction", "average_score", "" if avg is None else f"{avg:.2f}"))
    for score, count in result.score_distribution.items():
        rows.append(("satisfaction_score", f"{score} ({SCORE_LABELS[score]})", str(count)))
    return rows


def results_csv(result: AnalysisResult) -> str:
    """Render the results as CSV text with a header row."""
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(("section", "metric", "value"))
    writer.writerows(results_rows(result))
    return buffer.getvalue()
