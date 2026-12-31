#!/usr/bin/env python3
"""Nightly job: back up yesterday's telemetry to CSV, and run the data pipeline (ticket DEV-53).

    python scripts/nightly_export.py                           # yesterday, in UTC
    TARGET_DATE=2026-12-28 python scripts/nightly_export.py    # another day

Run it in the API's environment (services/api, after `uv sync`), or without activating it:
uv run --project services/api python scripts/nightly_export.py

It is a process of its own: it doesn't use FastAPI, and the API can be stopped. It is safe to run
at any time and any number of times. Each run is recorded in the job_runs table
(services/job_runner). The schedule is in scripts/nightly_export.cron.

The CSV is a backup. The pipeline reads telemetry_events in the database, never this file.
"""

from __future__ import annotations

import csv
import json
import logging
import os
import signal
import subprocess
import sys
import tempfile
import time
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "data"), str(ROOT / "services")]

import job_runner  # noqa: E402
from pipelines.db import get_engine  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.engine import Engine  # noqa: E402

JOB_NAME = "nightly_export"
RAW_DIR = Path(os.getenv("RAW_DIR", ROOT / "data/raw"))
PIPELINE = [sys.executable, str(ROOT / "data/pipelines/pipeline.py")]
PIPELINE_TIMEOUT = timedelta(minutes=30)
ZOMBIE_AFTER = timedelta(hours=2)  # longer than the job can ever take: the pipeline is stopped after 30 minutes
COLUMNS = ["id", "timestamp", "service", "event_type", "level", "value", "message", "tags"]

log = logging.getLogger(JOB_NAME)


def say(status: str, message: str, target_date: date | None = None, level: int = logging.INFO, **options) -> None:
    """Every line has a time, the job and its status."""
    day = f" target_date={target_date}" if target_date else ""
    log.log(level, "job=%s status=%s%s | %s", JOB_NAME, status, day, message, **options)


def resolve_target_date(now: datetime | None = None) -> date:
    """TARGET_DATE, or yesterday in UTC."""
    today = (now or datetime.now(timezone.utc)).date()
    asked = os.getenv("TARGET_DATE", "").strip()
    if not asked:
        return today - timedelta(days=1)
    try:
        target = datetime.strptime(asked, "%Y-%m-%d").date()
    except ValueError:
        raise ValueError(f"TARGET_DATE must be a date like 2026-12-28, not {asked!r}") from None
    if target >= today:
        # The file is written once. Today's would be a backup of half a day, for ever.
        raise ValueError(f"TARGET_DATE must be a day that is over (UTC), not {target}")
    return target


def export_csv(engine: Engine, target_date: date) -> tuple[Path, int | None]:
    """The events of a day. Returns the file and its rows, or None if the file was already there."""
    path = RAW_DIR / f"telemetry_{target_date}.csv"
    if path.exists():
        return path, None
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    query = text(
        f"select {', '.join(COLUMNS)} from telemetry_events"
        " where timestamp >= cast(:day as timestamp) at time zone 'UTC'"
        " and timestamp < (cast(:day as timestamp) + interval '1 day') at time zone 'UTC' order by timestamp, id")
    rows = 0
    # Written under another name and renamed at the end: if the script dies halfway, there is no
    # half file that the next run would take for a good one.
    handle, temporary = tempfile.mkstemp(dir=RAW_DIR, prefix=f".{path.name}.", text=True)
    try:
        with os.fdopen(handle, "w", newline="", encoding="utf-8") as file, engine.connect() as connection:
            writer = csv.writer(file)
            writer.writerow(COLUMNS)
            # In blocks: a busy day doesn't have to fit in memory.
            for row in connection.execution_options(yield_per=1000).execute(query, {"day": target_date}):
                event = row._mapping
                writer.writerow([event["id"], event["timestamp"].astimezone(timezone.utc).isoformat(), event["service"], event["event_type"],
                                 event["level"], event["value"], event["message"], json.dumps(event["tags"], ensure_ascii=False, sort_keys=True)])
                rows += 1
        os.chmod(temporary, 0o640)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise
    return path, rows


def _stop_group(process: subprocess.Popen) -> None:
    """Asks the pipeline to stop, so it can close its own record. What is left after 15 seconds is killed."""
    process.terminate()
    try:
        process.wait(timeout=15)
    except subprocess.TimeoutExpired:
        pass
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    process.wait()


def run_pipeline() -> None:
    """The pipeline in its own process. It keeps its own record, in reporting.pipeline_runs."""
    # The errors go to a file and not to a pipe: Prefect starts a helper process that would keep a pipe
    # open. For the same reason the pipeline has its own group, to stop all of it together.
    with tempfile.TemporaryFile("w+", encoding="utf-8", errors="replace") as output:
        process = subprocess.Popen(PIPELINE, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=output, start_new_session=True)
        try:
            process.wait(timeout=PIPELINE_TIMEOUT.total_seconds())
        except BaseException:  # too slow, or this script was stopped: the pipeline must not go on alone
            _stop_group(process)
            raise
        output.seek(0)
        errors = output.read()
    if process.returncode != 0:
        lines = [line for line in errors.strip().splitlines() if line.strip()]
        log.error("job=%s status=processing | Last lines of the pipeline:\n%s", JOB_NAME, "\n".join(lines[-15:]))
        raise RuntimeError(f"The pipeline ended with code {process.returncode}: {lines[-1] if lines else 'no message'}")


class Stopped(Exception):
    """Not InterruptedError: Python takes that one for a retry, and would go on waiting for the pipeline."""


def _stop(signum, frame) -> None:
    """A normal stop (kill, a server that restarts) becomes an error, so the run ends as failed."""
    raise Stopped(f"Stopped by {signal.Signals(signum).name}")


def main() -> int:
    from dotenv import load_dotenv

    load_dotenv(ROOT / "services/api/.env")
    logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(asctime)sZ %(levelname)s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S")
    logging.Formatter.converter = time.gmtime
    signal.signal(signal.SIGTERM, _stop)

    try:
        target_date = resolve_target_date()
    except ValueError as error:
        say("failed", str(error), level=logging.ERROR)
        return 2

    engine, run_id = get_engine(), None
    try:
        job_runner.create_table(engine)
        zombies = job_runner.fail_zombies(engine, JOB_NAME, ZOMBIE_AFTER)
        if zombies:
            say("failed", f"Closed {zombies} run(s) whose process no longer exists", level=logging.ERROR)
        if job_runner.has_processing_lock(engine, JOB_NAME):
            say("cancelled", "Another run is in progress", target_date)
            return 0
        if job_runner.has_completed_for_date(engine, JOB_NAME, target_date):
            say("skipped", "Already completed for this date", target_date)
            return 0

        run_id = job_runner.create_run(engine, JOB_NAME, target_date)
        say("pending", f"Run {run_id} created", target_date)
        if not job_runner.start_run(engine, run_id):
            job_runner.discard_run(engine, run_id)
            say("cancelled", "Another run started at the same time", target_date)
            return 0
        if job_runner.has_completed_for_date(engine, JOB_NAME, target_date):  # it ended between the question and the lock
            job_runner.discard_run(engine, run_id)
            say("skipped", "Already completed for this date", target_date)
            return 0
        say("processing", "Started", target_date)

        path, rows = export_csv(engine, target_date)
        say("processing", f"{path.name} already existed, not exported again" if rows is None else f"{path.name}: {rows} events", target_date)
        run_pipeline()
        say("processing", "The pipeline finished", target_date)
        job_runner.complete_run(engine, run_id)
        say("completed", "Finished", target_date)
        return 0
    except BaseException as error:  # also Ctrl+C and SIGTERM: no run may stay in processing
        signal.signal(signal.SIGTERM, signal.SIG_IGN)  # a second kill must not stop the record from being closed
        message = f"{type(error).__name__}: {error}"
        try:
            if run_id:
                job_runner.fail_run(engine, run_id, message)
        except Exception:
            say("failed", "The failure could not be recorded. A later run will close it", target_date, logging.ERROR, exc_info=True)
        say("failed", message, target_date, logging.ERROR, exc_info=error)
        return 1


if __name__ == "__main__":
    sys.exit(main())
