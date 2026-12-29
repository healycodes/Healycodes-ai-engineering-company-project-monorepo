# `packages/shared/python` (incident-analyzer)

Shared Python module with the validation rules and metrics for Nexova support-ticket CSV exports. No third-party dependencies.

Used by:

- `scripts/analyze.py`: command-line script (Phase 1)
- `services/api`: `POST /api/incidents/analyze` and `GET /api/incidents/results/export` (Phase 2)

Both call the same functions, so the console, the API and the backoffice always show the same numbers.

## Main functions

| Function                         | Returns                                        |
| -------------------------------- | ---------------------------------------------- |
| `analyze_file(path)`             | `AnalysisResult` for a CSV on disk             |
| `analyze_bytes(data, name)`      | `AnalysisResult` for uploaded bytes (UTF-8)    |
| `validate_row(row)`              | List of broken rules for one record            |
| `results_csv(result)`            | `section,metric,value` CSV, one metric per row |
| `AnalysisResult.to_dict()`       | JSON-friendly summary                          |

Unusable files (empty, wrong columns, not UTF-8, no records) raise `IncidentFileError`.

## Validation rules (from the BRIEFING)

A record is invalid if `client_company` is empty, `category` is not one of `TECHNICAL`, `BILLING`, `ACCESS`, `HR_QUERY`, `COMPLAINT`, `description` has fewer than 5 characters, `agent_id` does not match `AGT-XX`, `customer_email` has no `@`, `status` is not `OPEN`, `CLOSED` or `DISCARDED`, a `CLOSED` ticket has no `satisfaction_score`, or the score is outside 1–5. Invalid records are counted per rule and left out of the metrics.
