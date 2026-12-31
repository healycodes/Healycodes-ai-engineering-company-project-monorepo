"""The weekly pipeline and its endpoints, on a real PostgreSQL: it uses jsonb, a schema and upserts.

    TEST_DATABASE_URL=postgresql://postgres:local@localhost:5432/postgres uv run pytest tests/test_weekly_pipeline.py

Without TEST_DATABASE_URL these tests are skipped. Use a throwaway local database: they delete tables.
"""

import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from conftest import register_and_login
from test_inventory import ON_POSTGRES, api, headers  # noqa: F401  (fixtures)

pytestmark = pytest.mark.skipif(not ON_POSTGRES, reason="needs PostgreSQL")

WEEK = timedelta(days=7)


@pytest.fixture(scope="module", autouse=True)
def prefect():
    from prefect.testing.utilities import prefect_test_harness

    with prefect_test_harness():
        yield


@pytest.fixture
def pipeline(api, tmp_path, monkeypatch):  # noqa: F811
    """The pipeline on an empty reporting schema, without waiting between retries."""
    from pipelines import db, pipeline

    db.get_engine.cache_clear()
    with db.get_engine().begin() as connection:
        connection.execute(text("drop schema if exists reporting cascade"))
    for name in ("open_run", "record_phase", "read_telemetry_events", "upsert_weekly_kpis", "compare_events_with_orders", "close_run"):
        monkeypatch.setattr(getattr(pipeline, name), "retry_delay_seconds", 0)
    yield pipeline
    db.get_engine().dispose()
    db.get_engine.cache_clear()


def sql(query, **values):
    from pipelines.db import get_engine

    with get_engine().begin() as connection:
        result = connection.execute(text(query), values)
        return [dict(row) for row in result.mappings()] if result.returns_rows else None


def last_week() -> date:
    from pipelines.runs import current_week

    return current_week() - WEEK


def save(event_type="inbound_order_created", week=None, **tags) -> uuid.UUID:
    """One stored event, on the Wednesday of a week (last week by default)."""
    from sqlmodel import Session

    from database import get_engine
    from models import TelemetryRecord

    when = datetime.combine((week or last_week()) + timedelta(days=2), datetime.min.time(), timezone.utc)
    record = TelemetryRecord(id=uuid.uuid4(), timestamp=when, service="backoffice", event_type=event_type, level="info", tags={
        "office": "valencia", "programme_id": "b2b-sales", "currency": "EUR", "quantity": 10, "unit_cost": 12.5,
        "userId": "secret-user", **tags})
    key = record.id
    with Session(get_engine()) as session:
        session.add(record)
        session.commit()
    return key


def table():
    return sql("select * from reporting.weekly_office_program_performance order by week_start, office, programme_id")


def log():
    return sql("select * from reporting.pipeline_runs order by started_at")


def run(pipeline, **options):
    return pipeline.weekly_office_program_performance(**options)


class TestRuns:
    def test_happy_from_events_to_the_report(self, pipeline):
        save(), save("outbound_order_created"), save("outbound_order_created", office="miami", currency="USD")
        save("page_viewed")  # not one of the four
        save(week=last_week() + WEEK)  # this week isn't closed
        save(week=last_week() - 4 * WEEK)  # too old for a normal run
        summary = run(pipeline)
        assert (summary["events_read"], summary["rows"], summary["rows_written"]) == (3, 2, 2)
        assert [(r["office"], float(r["total_material_cost"]), r["kits_delivered_count"], r["currency"]) for r in table()] == [
            ("miami", 0.0, 1, "USD"), ("valencia", 125.0, 1, "EUR")]
        [entry] = log()
        assert (entry["status"], entry["phase"], entry["trigger"], entry["events_read"], entry["rows_written"], entry["error"]) == (
            "completed", "done", "schedule", 3, 2, None)
        assert entry["finished_at"] >= entry["started_at"]

    def test_running_twice_changes_nothing(self, pipeline):
        save(), save("outbound_order_created")
        run(pipeline)
        before = table()
        assert run(pipeline)["rows_written"] == 0
        assert table() == before  # not even computed_at
        assert log()[1]["changed_rows"] == []

    def test_a_late_event_replaces_the_row_and_is_recorded(self, pipeline):
        save(week=last_week() - 2 * WEEK)
        run(pipeline)
        save(week=last_week() - 2 * WEEK, quantity=2)
        run(pipeline)
        assert [float(r["total_material_cost"]) for r in table()] == [150.0]
        [change] = log()[1]["changed_rows"]
        assert (change["before"]["total_material_cost"], change["after"]["total_material_cost"]) == ("125.00", "150.00")

    def test_a_row_that_no_longer_comes_out_is_removed(self, pipeline):
        run(pipeline)
        sql("insert into reporting.weekly_office_program_performance (office, programme_id, week_start, currency)"
            " values ('valencia', 'old-rule', :week, 'EUR'), ('valencia', 'other-week', :older, 'EUR')",
            week=last_week(), older=last_week() - 10 * WEEK)
        run(pipeline)
        assert [r["programme_id"] for r in table()] == ["other-week"]

    def test_the_source_is_only_read(self, pipeline):
        save()
        before = sql("select * from telemetry_events order by id")
        run(pipeline)
        assert sql("select * from telemetry_events order by id") == before

    def test_weeks_missed_while_stopped_are_recovered(self, pipeline):
        run(pipeline)
        old = last_week() - 8 * WEEK
        sql("update reporting.pipeline_runs set window_start = :start, window_end = :end", start=old - WEEK, end=old)
        save(week=old)
        assert run(pipeline)["window_start"] == str(old)
        assert [r["week_start"] for r in table()] == [old]


class TestSubflows:
    def test_each_phase_runs_alone(self, pipeline):
        window = (last_week(), last_week() + WEEK)
        save(), save("outbound_order_created")
        events = pipeline.extract_office_programme_events(window)
        assert len(events) == 2
        rows, rejected = pipeline.transform_weekly_kpis(events)
        assert (len(rows), rejected) == (1, 0)
        run_id = pipeline.runs.request_run()
        assert pipeline.load_weekly_office_program_performance(run_id, window, rows) == 1
        assert pipeline.check_order_coverage(window, events)[0] >= 0

    def test_the_main_flow_calls_the_four_subflows(self, pipeline, monkeypatch):
        called = []
        for name in ("extract_office_programme_events", "transform_weekly_kpis",
                     "load_weekly_office_program_performance", "check_order_coverage"):
            real = getattr(pipeline, name)
            monkeypatch.setattr(pipeline, name, lambda *args, _real=real, **kwargs: called.append(_real.name) or _real(*args, **kwargs))
        run(pipeline)
        assert called == ["extract-office-programme-events", "transform-weekly-kpis",
                          "load-weekly-office-program-performance", "check-order-coverage"]


class TestFailures:
    def test_a_short_cut_is_survived(self, pipeline, monkeypatch):
        save()
        real, calls = pipeline.runs.set_phase, []

        def flaky(run_id, phase):
            calls.append(phase)
            if calls.count("loading") in (1, 2) and phase == "loading":
                raise OperationalError("update", {}, Exception("connection lost"))
            real(run_id, phase)

        monkeypatch.setattr(pipeline.runs, "set_phase", flaky)
        assert run(pipeline)["rows_written"] == 1
        assert calls.count("loading") == 3

    def test_a_failed_load_leaves_the_previous_report_and_the_next_run_repairs_it(self, pipeline, monkeypatch):
        save()
        run(pipeline)
        before = table()
        save("outbound_order_created"), save(office="miami", currency="USD")

        def broken(*args, **kwargs):  # after the upsert and before the commit
            raise ValueError("postgresql://user:password@host")

        with monkeypatch.context() as patch:
            patch.setattr(pipeline.json, "dumps", broken)
            with pytest.raises(ValueError):
                run(pipeline)
        assert table() == before
        failed = log()[1]
        assert (failed["status"], failed["phase"]) == ("failed", "loading")
        assert failed["error"].startswith("ValueError") and "password" not in failed["error"]
        run(pipeline)
        assert [(r["office"], r["kits_delivered_count"]) for r in table()] == [("miami", 0), ("valencia", 1)]

    def test_a_mistake_is_not_tried_again(self, pipeline, monkeypatch):
        calls = []
        monkeypatch.setattr(pipeline.runs, "set_phase", lambda *args: calls.append(args) or 1 / 0)
        with pytest.raises(ZeroDivisionError):
            run(pipeline)
        assert len(calls) == 1

    def test_the_optional_step_can_fail(self, pipeline):
        save()
        sql("alter table asset rename to asset_away")
        try:
            summary = run(pipeline)
        finally:
            sql("alter table asset_away rename to asset")
        assert summary["warnings"] == ["Coverage was not checked: that step failed."]
        assert (log()[0]["status"], len(table())) == ("completed", 1)

    def test_only_one_run_at_a_time_and_a_dead_one_does_not_block(self, pipeline):
        first = pipeline.runs.request_run()
        with pytest.raises(pipeline.runs.AlreadyRunning) as error:
            run(pipeline)
        assert error.value.run_id == first
        assert [r["status"] for r in log()] == ["running"]  # the refused run didn't touch it
        sql("update reporting.pipeline_runs set started_at = now() - interval '31 minutes'")
        run(pipeline)
        assert [r["status"] for r in log()] == ["failed", "completed"]

    def test_a_run_declared_dead_cannot_write(self, pipeline):
        window, slow = (last_week(), last_week() + WEEK), uuid.uuid4()
        pipeline.runs.open_run(slow, "manual", window)
        pipeline.runs.fail_run(slow, "closed")
        with pytest.raises(pipeline.runs.RunLost):
            pipeline.upsert_weekly_kpis.fn(slow, window, [])


class TestCacheAndCoverage:
    def test_the_same_events_are_calculated_once_in_an_hour(self, pipeline, monkeypatch):
        calls, real = [], pipeline.kpis.material_cost
        monkeypatch.setattr(pipeline.kpis, "material_cost", lambda events: calls.append(1) or real(events))
        save(programme_id=f"p-{uuid.uuid4()}")
        run(pipeline), run(pipeline)
        assert len(calls) == 1
        save()
        run(pipeline)
        assert len(calls) == 2  # a new event is never ignored

    def test_no_user_or_session_leaves_the_extraction(self, pipeline):
        save()
        events = pipeline.read_telemetry_events.fn((last_week(), last_week() + WEEK))
        assert "secret-user" not in events.to_json(default_handler=str)

    def test_orders_without_events_are_reported(self, pipeline):
        sql("update asset_entry set created_at = '2020-01-01'")
        sql("update asset_exit set created_at = '2020-01-01'")
        sql("update asset_entry set created_at = :when where asset_id = (select id from asset where sku = 'NXV-IT-001')",
            when=datetime.combine(last_week(), datetime.min.time(), timezone.utc))
        [orders] = sql("select count(*) as n from asset_entry where created_at > '2021-01-01'")
        assert orders["n"] > 0
        [warning] = run(pipeline)["warnings"]
        assert f"week of {last_week()}: telemetry has 0 of {orders['n']} orders" in warning
        assert log()[0]["orders_expected"] == orders["n"]


@pytest.fixture
def worker(pipeline, monkeypatch):
    """The queue, with a worker that does each task at once. Without Redis."""
    import task_queue

    sent = []

    def enqueue(name, run_id):
        sent.append((name, run_id))
        pipeline.run_requested(uuid.UUID(run_id))
        return "a-task-id"

    monkeypatch.setattr(task_queue, "enqueue", enqueue)
    return sent


@pytest.fixture
def manager(api, headers):  # noqa: F811
    from database import users_table

    users_table().update({"role": "manager"}, doc_ids=[api.get("/auth/me", headers=headers).json()["id"]])
    return headers


class TestEndpoints:
    KPI, LATEST, START = "/reporting/weekly-office-program-performance", "/reporting/pipeline-runs/latest", "/reporting/pipeline-runs"

    def test_happy_start_follow_and_read(self, api, pipeline, worker, manager):  # noqa: F811
        save(), save("outbound_order_created")
        started = api.post(self.START, headers=manager)
        assert started.status_code == 202
        assert started.json() == {"task_id": "a-task-id", "run_id": worker[0][1], "status": "pending"}
        assert worker[0][0] == "pipeline.run_weekly_performance"
        latest = api.get(self.LATEST, headers=manager).json()
        assert (latest["run_id"], latest["status"], latest["trigger"], latest["events_read"]) == (
            started.json()["run_id"], "completed", "manual", 2)
        assert log()[0]["triggered_by"] == api.get("/auth/me", headers=manager).json()["uuid"]
        assert api.get(self.KPI, headers=manager).json() == {"week_start": str(last_week()), "entries": [{
            "office": "valencia", "programme_id": "b2b-sales", "total_material_cost": 125.0, "kits_delivered_count": 1,
            "shortage_events_count": 0, "cost_variance_events_count": 0, "currency": "EUR"}]}

    def test_edge_a_quiet_week_is_not_a_week_without_a_report(self, api, pipeline, headers):  # noqa: F811
        assert api.get(self.KPI, headers=headers).status_code == 404
        assert api.get(self.LATEST, headers=headers).status_code == 404
        run(pipeline)
        assert api.get(self.KPI, headers=headers).json() == {"week_start": str(last_week()), "entries": []}
        older = api.get(self.KPI, params={"week_start": str(last_week() - 9 * WEEK)}, headers=headers)
        assert older.status_code == 404

    def test_edge_backfill_of_one_week(self, api, pipeline, worker, manager):  # noqa: F811
        old = last_week() - 9 * WEEK
        save(week=old)
        assert api.post(self.START, json={"week_start": str(old)}, headers=manager).status_code == 202
        assert api.get(self.KPI, params={"week_start": str(old)}, headers=manager).json()["entries"][0]["total_material_cost"] == 125.0
        assert (log()[0]["trigger"], log()[0]["window_end"]) == ("backfill", old + WEEK)

    def test_failure_wrong_week_or_busy(self, api, pipeline, manager):  # noqa: F811
        for week in (last_week() + timedelta(days=1), last_week() + WEEK):
            assert api.post(self.START, json={"week_start": str(week)}, headers=manager).status_code == 422
        assert api.get(self.KPI, params={"week_start": str(last_week() + timedelta(days=1))}, headers=manager).status_code == 422
        first = pipeline.runs.request_run()
        busy = api.post(self.START, headers=manager)
        assert busy.status_code == 409 and str(first) in busy.json()["detail"]

    def test_failure_permissions(self, api, pipeline, headers):  # noqa: F811
        assert api.post(self.START, headers=headers).status_code == 403
        assert log_is_empty()
        for path in (self.KPI, self.LATEST):
            assert api.get(path).status_code == 401
        assert api.post(self.START).status_code == 401

    def test_failure_without_the_queue_closes_the_run(self, api, pipeline, manager, monkeypatch):  # noqa: F811
        import task_queue

        def unavailable(*_):
            raise task_queue.QueueUnavailable

        monkeypatch.setattr(task_queue, "enqueue", unavailable)
        assert api.post(self.START, headers=manager).status_code == 503
        assert (log()[0]["status"], log()[0]["error"]) == ("failed", "The task queue was not available")


class TestForTheWorker:
    def test_failure_of_prefect_itself_closes_the_run(self, pipeline, monkeypatch):
        monkeypatch.setattr(pipeline, "weekly_office_program_performance", lambda **_: 1 / 0)
        with pytest.raises(ZeroDivisionError):  # the worker has to know, to try again
            pipeline.run_requested(pipeline.runs.request_run())
        assert (log()[0]["status"], log()[0]["error"][:17]) == ("failed", "ZeroDivisionError")

    def test_which_run_an_attempt_uses(self, pipeline):
        asked = pipeline.runs.request_run(triggered_by="someone")
        assert pipeline.runs.run_to_continue(asked) == asked  # the first attempt, or a worker that died
        pipeline.runs.fail_run(asked, "no")
        again = pipeline.runs.run_to_continue(asked)  # a retry: a new record for the same weeks
        assert again != asked
        first, second = log()
        assert [second[k] for k in ("trigger", "triggered_by", "window_start", "window_end", "status")] == [
            *(first[k] for k in ("trigger", "triggered_by", "window_start", "window_end")), "running"]
        pipeline.run_requested(again)
        assert pipeline.runs.run_to_continue(asked) is None  # done: a repeated message does nothing


def log_is_empty() -> bool:
    return sql("select to_regclass('reporting.pipeline_runs') as t")[0]["t"] is None
