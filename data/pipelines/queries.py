"""Reads the finished report (reporting.weekly_office_program_performance)."""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import text

from pipelines.db import get_engine
from pipelines.runs import PIPELINE, tables_exist


def get_weekly_performance(week_start: date | None = None) -> dict[str, Any] | None:
    """The rows of a week, by default the most recent one calculated.

    None if the week was never calculated. That is not the same as a week without activity,
    which has no entries.
    """
    with get_engine().connect() as connection:
        if not tables_exist(connection):
            return None
        week = connection.execute(text(
            "select coalesce(cast(:week as date), max(window_end) - 7) from reporting.pipeline_runs"
            " where pipeline = :pipeline and status = 'completed'"
            " and (cast(:week as date) is null or (window_start <= :week and window_end > :week))"
            " having count(*) > 0"), {"week": week_start, "pipeline": PIPELINE}).scalar()
        if week is None:
            return None
        rows = connection.execute(text(
            "select office, programme_id, total_material_cost, kits_delivered_count, shortage_events_count,"
            " cost_variance_events_count, currency from reporting.weekly_office_program_performance"
            " where week_start = :week order by office, programme_id"), {"week": week}).mappings().all()
    return {"week_start": week, "entries": [dict(row) for row in rows]}
