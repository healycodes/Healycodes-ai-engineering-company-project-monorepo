"""Weekly Office & Programme Performance pipeline (design: PIPELINE_DESIGN.md).

Reads telemetry_events, calculates the four KPIs of nexova-BRIEFING.md, and writes
reporting.weekly_office_program_performance.

The main flow only coordinates. Each phase is a subflow that can also run alone:

    weekly_office_program_performance
    |-- extract_office_programme_events      telemetry_events -> events
    |-- transform_weekly_kpis                events -> rows, with one task per KPI
    |-- load_weekly_office_program_performance   rows -> reporting schema
    `-- check_order_coverage                 optional: did telemetry miss orders?

Run it from the repository root, in the API's environment (services/api, after `uv sync`):

    python data/pipelines/pipeline.py                      # the last 4 closed weeks
    python data/pipelines/pipeline.py --week 2026-12-21    # only one week (backfill)
    python data/pipelines/pipeline.py --serve              # stay on, and run every Monday at 06:00 UTC

Without activating the environment: uv run --project services/api python data/pipelines/pipeline.py
It uses DATABASE_URL, from the environment or from services/api/.env.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import uuid
from datetime import date, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT / "data") not in sys.path:
    sys.path.insert(0, str(ROOT / "data"))  # `pipelines` and `process`, also when this file runs as a script

os.environ.setdefault("PREFECT_SERVER_ANALYTICS_ENABLED", "false")

import pandas as pd  # noqa: E402
from prefect import flow, get_run_logger, runtime, task  # noqa: E402
from prefect.variables import Variable  # noqa: E402
from sqlalchemy import bindparam, text  # noqa: E402
from sqlalchemy.exc import InterfaceError, OperationalError  # noqa: E402

from pipelines import runs  # noqa: E402
from pipelines.db import get_engine  # noqa: E402
from process import weekly_performance as kpis  # noqa: E402
from process.weekly_performance import COLUMNS, EVENT_TYPES, KEY, RULES_VERSION, week_start  # noqa: E402

SCHEDULE = "0 6 * * 1"  # Mondays 06:00 UTC: the week closed 6 hours before, and nobody has started work yet
MIN_COVERAGE = 0.95
KPIS = ["total_material_cost", "kits_delivered_count", "shortage_events_count", "cost_variance_events_count", "currency"]


def _is_connection_problem(task_, task_run, state) -> bool:
    """Only try again what can work the second time. A mistake in a query fails the same way three times."""
    try:
        state.result()
    except (OperationalError, InterfaceError):
        return True
    except Exception:
        return False
    return False


# Three more tries, after 10, 30 and 60 seconds: Supabase's short cuts last seconds, and a restart
# of the database about a minute. If it takes longer, a person has to look, so the run fails.
DATABASE_RETRIES: dict[str, Any] = {
    "retries": 3, "retry_delay_seconds": [10, 30, 60], "retry_condition_fn": _is_connection_problem,
}


# ------------------------------------------------------------------ tasks

@task(**DATABASE_RETRIES)
def open_run(run_id: uuid.UUID, trigger: str, window: tuple[date, date], triggered_by: str | None) -> None:
    runs.open_run(run_id, trigger, window, triggered_by)


@task(**DATABASE_RETRIES)
def record_phase(run_id: uuid.UUID, phase: str) -> None:
    """How far the run got: where to look if it fails."""
    runs.set_phase(run_id, phase)


@task(**DATABASE_RETRIES)
def read_telemetry_events(window: tuple[date, date]) -> pd.DataFrame:
    """Read only: the four event types of the BRIEFING, in the weeks of this run."""
    query = text(
        "select id, event_type, timestamp, tags from telemetry_events"
        " where event_type in :types"
        " and timestamp >= cast(:start as timestamp) at time zone 'UTC'"
        " and timestamp < cast(:end as timestamp) at time zone 'UTC' order by id"
    ).bindparams(bindparam("types", expanding=True))
    with get_engine().connect() as connection:
        rows = connection.execute(query, {"types": EVENT_TYPES, "start": window[0], "end": window[1]}).all()
    events = pd.DataFrame(rows, columns=["id", "event_type", "timestamp", "tags"])
    # Out of tags, only what the KPIs need: the ids of the user and the session go no further.
    fields = COLUMNS[3:]
    return events.assign(**{field: events["tags"].str.get(field) for field in fields})[COLUMNS] if rows \
        else pd.DataFrame(columns=COLUMNS)


def events_cache_key(context, parameters: dict[str, Any]) -> str:
    """Same KPI, same events and same rules = same result. A late event changes the key, so it is never ignored."""
    content = parameters["events"].to_json(orient="records", date_format="iso", default_handler=str)
    return f"{context.task.name}-" + hashlib.sha256(f"{RULES_VERSION}|{content}".encode()).hexdigest()


# The result of each KPI is reused for one hour: a second run soon after (a person who clicks twice, or
# a run that failed in the load) doesn't calculate it again. After that it is calculated from scratch.
# No retries: they use no external service, so the same input would fail the same way.
KPI_CACHE: dict[str, Any] = {"cache_key_fn": events_cache_key, "cache_expiration": timedelta(hours=1), "persist_result": True}


@task
def set_aside_invalid_events(events: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    return kpis.valid_events(events)


@task(**KPI_CACHE)
def material_cost_per_office_programme(events: pd.DataFrame) -> pd.DataFrame:
    return kpis.material_cost(events)


@task(**KPI_CACHE)
def kits_delivered(events: pd.DataFrame) -> pd.DataFrame:
    return kpis.kits_delivered(events)


@task(**KPI_CACHE)
def shortage_frequency(events: pd.DataFrame) -> pd.DataFrame:
    return kpis.shortage_frequency(events)


@task(**KPI_CACHE)
def cost_variance_frequency(events: pd.DataFrame) -> pd.DataFrame:
    return kpis.cost_variance_frequency(events)


@task
def weekly_kpi_rows(cost: pd.DataFrame, kits: pd.DataFrame, shortages: pd.DataFrame, variances: pd.DataFrame) -> list[dict[str, Any]]:
    return kpis.weekly_rows(cost, kits, shortages, variances)


@task(**DATABASE_RETRIES)  # safe to repeat: the load is idempotent
def upsert_weekly_kpis(run_id: uuid.UUID, window: tuple[date, date], rows: list[dict[str, Any]]) -> int:
    """Replace the weeks of this run, in one transaction: either all of it is there or nothing changes."""
    weeks = {"start": window[0], "end": window[1]}
    with get_engine().begin() as connection:
        alive = connection.execute(text(
            "select 1 from reporting.pipeline_runs where run_id = :run_id and status = 'running' for update"),
            {"run_id": run_id}).scalar()
        if not alive:
            raise runs.RunLost("The run was closed by another one. Nothing was written.")

        before = _rows_by_key(connection.execute(text(
            f"select {', '.join(KEY + KPIS)} from reporting.weekly_office_program_performance"
            " where week_start >= :start and week_start < :end"), weeks).mappings())
        if rows:
            connection.execute(text(
                "insert into reporting.weekly_office_program_performance as t"
                f" ({', '.join(KEY + KPIS)}) values ({', '.join(f':{c}' for c in KEY + KPIS)})"
                " on conflict (office, programme_id, week_start) do update set"
                f" {', '.join(f'{c} = excluded.{c}' for c in KPIS)}, computed_at = now()"
                # An equal row is left alone, so a repeated run changes nothing, not even computed_at.
                f" where ({', '.join(f't.{c}' for c in KPIS)}) is distinct from ({', '.join(f'excluded.{c}' for c in KPIS)})"),
                rows)
        after = _rows_by_key(rows)
        gone = [dict(zip(KEY, key)) for key in before.keys() - after.keys()]
        if gone:  # only after a change in the rules: events never disappear
            connection.execute(text(
                "delete from reporting.weekly_office_program_performance"
                " where office = :office and programme_id = :programme_id and week_start = :week_start"), gone)

        written = sum(before.get(key) != row for key, row in after.items())
        changed = [{**dict(zip(KEY, key)), "before": old, "after": after.get(key)}
                   for key, old in before.items() if old != after.get(key)]
        # In the same transaction as the rows, so the log can't miss a change that was published.
        connection.execute(text(
            "update reporting.pipeline_runs set rows_written = coalesce(rows_written, 0) + :written,"
            " changed_rows = changed_rows || cast(:changed as jsonb) where run_id = :run_id"),
            {"run_id": run_id, "written": written, "changed": json.dumps(changed, default=str)})
    return written


def _rows_by_key(rows) -> dict[tuple, dict[str, Any]]:
    return {tuple(row[k] for k in KEY): {k: row[k] for k in KPIS} for row in rows}


# Optional, so only one more try: the report doesn't wait for it.
@task(retries=1, retry_delay_seconds=5)
def compare_events_with_orders(window: tuple[date, date], events: pd.DataFrame) -> tuple[int, list[str]]:
    """Did telemetry miss orders? Compares the order events with the orders in the inventory."""
    query = text(
        "select lower(o.office) as office, cast(date_trunc('week', o.created_at at time zone 'UTC') as date) as week, count(*) as orders"
        " from (select asset_id, office, created_at from asset_entry"
        "       union all select asset_id, office, created_at from asset_exit) o"
        " join asset a on a.id = o.asset_id"
        " where a.product_category is not null"  # the others send no events
        " and o.created_at >= cast(:start as timestamp) at time zone 'UTC'"
        " and o.created_at < cast(:end as timestamp) at time zone 'UTC'"
        " group by 1, 2 order by 2, 1")
    with get_engine().connect() as connection:
        orders = connection.execute(query, {"start": window[0], "end": window[1]}).all()
    sent = events[events["event_type"].isin(["inbound_order_created", "outbound_order_created"])]
    found = sent.groupby([sent["office"], week_start(sent["timestamp"])]).size().to_dict() if len(sent) else {}
    minimum = float(Variable.get("pipeline_min_coverage", default=MIN_COVERAGE))
    warnings = [f"{office}, week of {week}: telemetry has {found.get((office, week), 0)} of {total} orders. The KPIs may be too low."
                for office, week, total in orders if found.get((office, week), 0) < total * minimum]
    return sum(total for *_, total in orders), warnings


@task(**DATABASE_RETRIES)
def close_run(run_id: uuid.UUID, events_read: int, events_rejected: int, orders_expected: int | None, warnings: list[str]) -> None:
    runs.close_run(run_id, events_read=events_read, events_rejected=events_rejected,
                   orders_expected=orders_expected, warnings=warnings)


# ------------------------------------------------------------------ subflows
# Everything they need comes in as a parameter, and everything they make goes out as a result.

@flow(name="extract-office-programme-events", validate_parameters=False)
def extract_office_programme_events(window: tuple[date, date]) -> pd.DataFrame:
    """Phase 1. The four event types of the BRIEFING, in the weeks of the run."""
    return read_telemetry_events(window)


@flow(name="transform-weekly-kpis", validate_parameters=False)
def transform_weekly_kpis(events: pd.DataFrame) -> tuple[list[dict[str, Any]], int]:
    """Phase 2. The four KPIs by office, programme and week, and the number of events set aside."""
    valid, rejected = set_aside_invalid_events(events)
    rows = weekly_kpi_rows(
        cost=material_cost_per_office_programme(valid),
        kits=kits_delivered(valid),
        shortages=shortage_frequency(valid),
        variances=cost_variance_frequency(valid),
    )
    return rows, rejected


@flow(name="load-weekly-office-program-performance", validate_parameters=False)
def load_weekly_office_program_performance(run_id: uuid.UUID, window: tuple[date, date], rows: list[dict[str, Any]]) -> int:
    """Phase 3. Replaces the weeks of the run. Returns how many rows changed."""
    return upsert_weekly_kpis(run_id, window, rows)


@flow(name="check-order-coverage", validate_parameters=False)
def check_order_coverage(window: tuple[date, date], events: pd.DataFrame) -> tuple[int, list[str]]:
    """Optional. Orders in the inventory for these weeks, and a warning where telemetry has too few."""
    return compare_events_with_orders(window, events)


# ------------------------------------------------------------------ main flow

_opened: dict[str, uuid.UUID] = {}  # Prefect's flow run -> our run, for the hook below


def mark_failed(flow_, flow_run, state) -> None:
    """Prefect calls it when the flow fails. A run that never opened has nothing to close."""
    run_id = _opened.pop(str(flow_run.id), None)
    if run_id is None:
        return
    try:
        state.result()
    except BaseException as error:
        name = type(error).__name__
    else:
        name = "Unknown"
    # Only the type: the text of a database error can include its address.
    runs.fail_run(run_id, f"{name} (details in the Prefect log)")


@flow(name="weekly-office-program-performance", on_failure=[mark_failed], on_crashed=[mark_failed])
def weekly_office_program_performance(
    window_start: date | None = None,
    window_end: date | None = None,
    trigger: str = "schedule",
    triggered_by: str | None = None,
    run_id: uuid.UUID | None = None,
) -> dict[str, Any]:
    """The API opens the run itself, to answer at once, and passes its run_id. Otherwise it is opened here."""
    logger = get_run_logger()
    me = str(runtime.flow_run.id)
    if run_id:
        _opened[me] = run_id
        window = runs.get_window(run_id)
    else:
        if window_start and window_end:
            window = (window_start, window_end)
        else:
            window = runs.default_window(int(Variable.get("pipeline_window_weeks", default=runs.WINDOW_WEEKS)))
        run_id = uuid.uuid4()
        open_run(run_id, trigger, window, triggered_by)
        _opened[me] = run_id
    logger.info("Run %s: weeks from %s until %s", run_id, *window)

    # Critical: if one of these fails, the flow stops.
    record_phase(run_id, "extracting")
    events = extract_office_programme_events(window)
    record_phase(run_id, "transforming")
    rows, rejected = transform_weekly_kpis(events)
    record_phase(run_id, "loading")
    written = load_weekly_office_program_performance(run_id, window, rows)

    # Optional: return_state=True gives back the state instead of raising, so a failure here
    # only becomes a warning. The report is already published.
    coverage = check_order_coverage(window, events, return_state=True)
    if coverage.is_completed():
        orders, warnings = coverage.result()
    else:
        orders, warnings = None, ["Coverage was not checked: that step failed."]
    if rejected:
        warnings = [*warnings, f"{rejected} event(s) set aside: no valid office, programme, currency or cost."]
    for warning in warnings:
        logger.warning(warning)

    close_run(run_id, len(events), rejected, orders, warnings)
    _opened.pop(me, None)
    return {"run_id": str(run_id), "window_start": str(window[0]), "window_end": str(window[1]), "events_read": len(events),
            "events_rejected": rejected, "rows": len(rows), "rows_written": written, "warnings": warnings}


def run_requested(run_id: uuid.UUID) -> dict[str, Any]:
    """For the worker: run the flow for a run that is already open in the log."""
    try:
        return weekly_office_program_performance(run_id=run_id)
    except Exception as error:
        # The hook has already closed it, unless Prefect itself couldn't start.
        runs.fail_run(run_id, f"{type(error).__name__} (details in the Prefect log)")
        raise


def main() -> int:
    from dotenv import load_dotenv

    load_dotenv(ROOT / "services/api/.env")
    parser = argparse.ArgumentParser(description="Weekly Office & Programme Performance pipeline")
    parser.add_argument("--week", type=date.fromisoformat, help="only this closed week (a Monday, YYYY-MM-DD)")
    parser.add_argument("--serve", action="store_true", help="stay on and run every Monday at 06:00 UTC")
    args = parser.parse_args()
    if args.serve:
        weekly_office_program_performance.serve(name="weekly", cron=SCHEDULE)
        return 0
    options: dict[str, Any] = {"trigger": "cli"}
    if args.week:
        try:
            runs.check_week(args.week)
        except ValueError as error:
            parser.error(str(error))
        options = {"trigger": "backfill", "window_start": args.week, "window_end": args.week + runs.WEEK}
    try:
        print(json.dumps(weekly_office_program_performance(**options), indent=2))
    except runs.AlreadyRunning as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
