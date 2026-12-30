"""The nightly job (scripts/nightly_export.py) and its control table (services/job_runner).

    uv run --project services/api python -m pytest tests/scripts/test_nightly_export.py

Most of them start the script as a real process, so they need PostgreSQL. Without TEST_DATABASE_URL
those are skipped. Use a throwaway local database: they delete tables.

    TEST_DATABASE_URL=postgresql://postgres:local@localhost:5432/postgres uv run --project services/api ...
"""

import csv
import json
import os
import signal
import subprocess
import sys
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "services"), str(ROOT / "data")]

import job_runner  # noqa: E402
import nightly_export  # noqa: E402

URL = os.getenv("TEST_DATABASE_URL", "")
JOB, DAY = "nightly_export", date(2026, 12, 22)
needs_postgres = pytest.mark.skipif(not URL.startswith("postgresql"), reason="needs PostgreSQL")


# ------------------------------------------------------------------ without a database

class TestTargetDate:
    now = datetime(2026, 12, 30, 2, 0, tzinfo=timezone.utc)

    def test_yesterday_in_utc(self, monkeypatch):
        monkeypatch.delenv("TARGET_DATE", raising=False)
        assert nightly_export.resolve_target_date(self.now) == date(2026, 12, 29)

    def test_another_day(self, monkeypatch):
        monkeypatch.setenv("TARGET_DATE", "2026-12-01")
        assert nightly_export.resolve_target_date(self.now) == date(2026, 12, 1)

    @pytest.mark.parametrize("value", ["yesterday", "2026-13-01", "01/12/2026", "2026-12-30", "2027-01-01"])
    def test_a_wrong_day_or_one_that_is_not_over(self, monkeypatch, value):
        monkeypatch.setenv("TARGET_DATE", value)
        with pytest.raises(ValueError, match="TARGET_DATE"):
            nightly_export.resolve_target_date(self.now)


def test_the_script_is_independent_from_the_api():
    code = "import sys; sys.path.insert(0, 'scripts'); import nightly_export; print('fastapi' in sys.modules, 'main' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True).stdout
    assert out.split() == ["False", "False"]


def test_an_error_never_keeps_a_password():
    assert job_runner._safe("bad link postgresql://user:secret@host/db") == "bad link postgresql://***@host/db"


# ------------------------------------------------------------------ with PostgreSQL

@pytest.fixture
def engine():
    if make_url(URL).host not in ("localhost", "127.0.0.1"):
        pytest.exit("TEST_DATABASE_URL must be a local database: these tests delete its tables.")
    engine = create_engine(make_url(URL).set(drivername="postgresql+psycopg2"))
    with engine.begin() as connection:
        connection.execute(text("drop table if exists job_runs, telemetry_events"))
        connection.execute(text(
            "create table telemetry_events (id uuid primary key, timestamp timestamptz, service text, event_type text,"
            " level text, value numeric, message text, tags jsonb)"))
        for when in ("2026-12-21T23:59:59.999Z", "2026-12-22T00:00:00Z", "2026-12-22T23:59:59.999Z", "2026-12-23T00:00:00Z"):
            connection.execute(text("insert into telemetry_events values (:id, :t, 'backoffice', 'page_viewed', 'info', null, null, :tags)"),
                               {"id": uuid.uuid4(), "t": when, "tags": json.dumps({"route": "/año", "quote": 'a "b", c'})})
    yield engine
    engine.dispose()


class Job:
    """Starts the script with a fake pipeline that writes one line each time it runs."""

    def __init__(self, folder: Path):
        self.folder, self.calls = folder, folder / "calls.txt"
        self.set_pipeline("pass")

    def set_pipeline(self, code: str) -> None:
        (self.folder / "fake.py").write_text(f"import sys, time\nopen({str(self.calls)!r}, 'a').write('x\\n')\n{code}\n")

    def start(self, day=DAY) -> subprocess.Popen:
        code = (f"import sys; sys.path.insert(0, {str(ROOT / 'scripts')!r}); import nightly_export as n;"
                f" n.PIPELINE = [sys.executable, {str(self.folder / 'fake.py')!r}]; sys.exit(n.main())")
        env = {**os.environ, "DATABASE_URL": URL, "RAW_DIR": str(self.folder / "raw"), "TARGET_DATE": str(day)}
        return subprocess.Popen([sys.executable, "-c", code], env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def run(self, day=DAY) -> tuple[int, str]:
        process = self.start(day)
        output, _ = process.communicate(timeout=60)
        return process.returncode, output

    def pipeline_runs(self) -> int:
        return len(self.calls.read_text().splitlines()) if self.calls.exists() else 0


@pytest.fixture
def job(tmp_path, engine):
    return Job(tmp_path)


def statuses(engine) -> list[str]:
    return [run["status"] for run in reversed(job_runner.get_runs(engine, JOB))]


def wait_for(condition) -> None:
    limit = time.time() + 20
    while not condition():
        assert time.time() < limit, "it never happened"
        time.sleep(0.05)


@needs_postgres
class TestNightlyExport:
    def test_happy_csv_pipeline_and_record(self, job, engine):
        code, output = job.run()
        assert code == 0
        with open(job.folder / "raw/telemetry_2026-12-22.csv", newline="", encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
        assert [row["timestamp"] for row in rows] == ["2026-12-22T00:00:00+00:00", "2026-12-22T23:59:59.999000+00:00"]
        assert json.loads(rows[0]["tags"]) == {"route": "/año", "quote": 'a "b", c'}
        assert job.pipeline_runs() == 1
        [run] = job_runner.get_runs(engine, JOB)
        assert (run["status"], run["target_date"], run["error_message"]) == ("completed", DAY, None)
        assert run["created_at"] <= run["started_at"] <= run["finished_at"]
        for status in ("pending", "processing", "completed"):
            assert f"INFO job=nightly_export status={status} target_date=2026-12-22" in output

    def test_the_same_day_twice_is_done_once(self, job, engine):
        job.run()
        before = (job.folder / "raw/telemetry_2026-12-22.csv").stat().st_mtime_ns
        code, output = job.run()
        assert (code, job.pipeline_runs(), statuses(engine)) == (0, 1, ["completed"])
        assert (job.folder / "raw/telemetry_2026-12-22.csv").stat().st_mtime_ns == before
        assert "status=skipped" in output

    def test_another_day_is_not_a_duplicate(self, job, engine):
        job.run()
        job.run(DAY - timedelta(days=1))
        assert (job.pipeline_runs(), statuses(engine)) == (2, ["completed", "completed"])

    def test_two_at_once_only_one_works(self, job, engine):
        job.set_pipeline("time.sleep(2)")
        processes = [job.start() for _ in range(4)]
        outputs = [process.communicate(timeout=60)[0] for process in processes]
        assert [process.returncode for process in processes] == [0] * 4
        assert (job.pipeline_runs(), statuses(engine)) == (1, ["completed"])
        assert sum("status=completed" in output for output in outputs) == 1
        assert sum("status=cancelled" in output or "status=skipped" in output for output in outputs) == 3

    def test_a_failed_pipeline_ends_as_failed_and_can_run_again(self, job, engine):
        job.set_pipeline("sys.exit('no connection')")
        code, output = job.run()
        [run] = job_runner.get_runs(engine, JOB)
        assert (code, run["status"]) == (1, "failed")
        assert run["error_message"] == "RuntimeError: The pipeline ended with code 1: no connection"
        assert "ERROR job=nightly_export status=failed" in output
        job.set_pipeline("pass")
        assert job.run()[0] == 0
        assert statuses(engine) == ["failed", "completed"]

    def test_a_failed_export_leaves_no_file(self, job, engine):
        with engine.begin() as connection:
            connection.execute(text("alter table telemetry_events drop column tags"))
        assert job.run()[0] == 1
        assert (statuses(engine), job.pipeline_runs(), list((job.folder / "raw").iterdir())) == (["failed"], 0, [])

    def test_stopping_it_does_not_leave_a_zombie_or_the_pipeline_alone(self, job, engine):
        # Like Prefect: a helper process that inherits the output and outlives its parent.
        job.set_pipeline("import subprocess; helper = subprocess.Popen(['sleep', '60'])\n"
                         f"open({str(job.folder / 'pid')!r}, 'w').write(str(helper.pid)); time.sleep(60)")
        process = job.start()
        wait_for(lambda: (job.folder / "pid").exists() and (job.folder / "pid").read_text())
        process.send_signal(signal.SIGTERM)
        process.communicate(timeout=30)
        [run] = job_runner.get_runs(engine, JOB)
        assert (process.returncode, run["status"], run["error_message"]) == (1, "failed", "Stopped: Stopped by SIGTERM")
        helper = (job.folder / "pid").read_text()
        state = subprocess.run(["ps", "-o", "stat=", "-p", helper], capture_output=True, text=True).stdout.strip()
        assert state == "" or state.startswith("Z")  # gone, or only waiting to be removed by the system

    def test_after_a_power_cut_a_later_run_closes_the_record(self, job, engine):
        job.set_pipeline("time.sleep(3)")
        process = job.start()
        wait_for(lambda: job.pipeline_runs() == 1)
        process.kill()  # nothing can be recorded
        process.communicate()
        assert statuses(engine) == ["processing"]
        assert "status=cancelled" in job.run()[1]  # it could still be running
        with engine.begin() as connection:
            connection.execute(text("update job_runs set started_at = now() - interval '3 hours'"))
        job.set_pipeline("pass")
        assert job.run()[0] == 0
        assert statuses(engine) == ["failed", "completed"]


@needs_postgres
class TestJobRunner:
    def test_the_lock_is_the_status(self, engine):
        job_runner.create_table(engine)
        first, second = (job_runner.create_run(engine, JOB, DAY - timedelta(days=n)) for n in (0, 1))
        other_job = job_runner.create_run(engine, "another_job", DAY)
        assert not job_runner.has_processing_lock(engine, JOB)
        assert job_runner.start_run(engine, first)
        assert job_runner.has_processing_lock(engine, JOB)
        assert not job_runner.start_run(engine, second)  # also for another date
        assert job_runner.start_run(engine, other_job)
        job_runner.fail_run(engine, first, "x" * 900)
        assert not job_runner.has_processing_lock(engine, JOB)
        assert job_runner.start_run(engine, second)
        assert len(job_runner.get_runs(engine, JOB)[-1]["error_message"]) == 500

    def test_a_closed_run_never_changes(self, engine):
        job_runner.create_table(engine)
        run = job_runner.create_run(engine, JOB, DAY)
        job_runner.start_run(engine, run)
        job_runner.complete_run(engine, run)
        job_runner.fail_run(engine, run, "late")
        assert statuses(engine) == ["completed"]
        assert job_runner.has_completed_for_date(engine, JOB, DAY)
        assert not job_runner.has_completed_for_date(engine, JOB, DAY + timedelta(days=1))
        assert not job_runner.start_run(engine, run)
