"""Shared incident-file analysis for Nexova (used by scripts/ and services/api)."""

from .core import (  # noqa: F401
    CATEGORIES,
    COMPANY_NAME,
    RULE_LABELS,
    SCORE_LABELS,
    STATUSES,
    AnalysisResult,
    IncidentFileError,
    analyze_bytes,
    analyze_file,
    analyze_text,
    results_csv,
    results_rows,
    validate_row,
)
