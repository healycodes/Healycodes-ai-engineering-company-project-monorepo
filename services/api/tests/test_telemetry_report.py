"""Technical report: the numbers, the period, the cache and the endpoint."""

import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import sqlalchemy
from sqlmodel import Session

from models import TelemetryRecord
from telemetry import analysis, report
from test_inventory import api, headers  # noqa: F401  (fixtures)

DAY1 = datetime(2026, 12, 28, tzinfo=timezone.utc)
DAY2 = DAY1 + timedelta(days=1)
END = DAY1 + timedelta(days=7)


@pytest.fixture(autouse=True)
def empty_cache():
    report.clear_cache()
    yield
    report.clear_cache()


def save(*events) -> None:
    """Each event is (time, event_type) or (time, event_type, value, tags)."""
    import database
    from telemetry.contract import EVENTS

    with Session(database.get_engine()) as session:
        for when, event_type, *rest in events:
            value, tags = rest or (None, {})
            session.add(TelemetryRecord(id=uuid.uuid4(), timestamp=when.astimezone(timezone.utc), service="backoffice", event_type=event_type,
                                        level=EVENTS[event_type].level, value=value, tags=tags))
        session.commit()


def call(when, ms, rate=0.1, endpoint="/suppliers", method="GET"):
    return (when, "api_latency_recorded", ms, {"endpoint": endpoint, "method": method, "sample_rate": rate})


class TestEventsPerDay:
    def test_counts_by_day_and_type(self, api):  # noqa: F811
        save((DAY1, "page_viewed"), (DAY1, "page_viewed"), (DAY1, "user_login_failed"), (DAY2, "page_viewed"))
        assert analysis.events_per_day(DAY1, END) == [
            {"date": "2026-12-28", "event_type": "page_viewed", "count": 2},
            {"date": "2026-12-28", "event_type": "user_login_failed", "count": 1},
            {"date": "2026-12-29", "event_type": "page_viewed", "count": 1},
        ]

    def test_start_is_included_and_end_is_not(self, api):  # noqa: F811
        tick = timedelta(microseconds=1)
        save((DAY1 - tick, "page_viewed"), (DAY1, "page_viewed"), (DAY2 - tick, "page_viewed"), (DAY2, "page_viewed"))
        assert analysis.events_per_day(DAY1, DAY2) == [{"date": "2026-12-28", "event_type": "page_viewed", "count": 2}]


class TestErrorRate:
    def test_share_of_the_day_and_zeros(self, api):  # noqa: F811
        save((DAY1, "api_request_failed"), (DAY1, "page_viewed"), (DAY1, "page_viewed"), (DAY2, "page_viewed"))
        rows = {(r["date"], r["event_type"]): (r["errors"], r["total_events"], r["error_rate"])
                for r in analysis.error_rate_by_type(DAY1, END)}
        assert rows == {
            ("2026-12-28", "api_request_failed"): (1, 3, 0.3333), ("2026-12-28", "frontend_error_captured"): (0, 3, 0.0),
            ("2026-12-29", "api_request_failed"): (0, 1, 0.0), ("2026-12-29", "frontend_error_captured"): (0, 1, 0.0),
        }


class TestLatency:
    def test_sampled_calls_weigh_what_they_stand_for(self, api):  # noqa: F811
        # 2 fast calls recorded out of about 20, and the only slow one.
        save(call(DAY1, 100), call(DAY1, 200), call(DAY1, 3000, rate=1))
        assert analysis.api_latency_per_day(DAY1, END) == [{
            "date": "2026-12-28", "endpoint": "/suppliers", "method": "GET", "samples": 3, "estimated_calls": 21,
            "avg_ms": 285.7, "p95_ms": 200.0, "max_ms": 3000.0, "slow_share": 0.0476}]

    def test_one_row_per_day_endpoint_and_method(self, api):  # noqa: F811
        save(call(DAY1, 10), call(DAY2, 20), call(DAY1, 30, method="POST"), call(DAY1, 40, endpoint="/users"))
        rows = analysis.api_latency_per_day(DAY1, END)
        assert [(r["date"][-2:], r["endpoint"], r["method"], r["avg_ms"], r["p95_ms"]) for r in rows] == [
            ("28", "/suppliers", "GET", 10, 10), ("28", "/suppliers", "POST", 30, 30),
            ("28", "/users", "GET", 40, 40), ("29", "/suppliers", "GET", 20, 20)]

    def test_rows_without_what_the_metric_needs_are_left_out(self, api):  # noqa: F811
        save(call(DAY1, 10, endpoint=None), call(DAY1, None), call(DAY1, 10, rate=0), (DAY1, "api_latency_recorded", 5, {}))
        assert analysis.api_latency_per_day(DAY1, END) == []


class TestLoginFailures:
    def test_rate_per_day(self, api):  # noqa: F811
        save((DAY1, "user_login_failed"), (DAY1, "user_login_succeeded"), (DAY1, "user_login_succeeded"),
             (DAY2, "user_login_failed"), (DAY1, "page_viewed"))
        assert analysis.auth_failure_rate(DAY1, END) == [
            {"date": "2026-12-28", "attempts": 3, "failed": 1, "failure_rate": 0.3333},
            {"date": "2026-12-29", "attempts": 1, "failed": 1, "failure_rate": 1.0}]


METRICS = [analysis.events_per_day, analysis.error_rate_by_type, analysis.api_latency_per_day, analysis.auth_failure_rate]


@pytest.mark.parametrize("metric", METRICS)
def test_every_metric(api, metric):  # noqa: F811
    """No data, days in UTC, same answer twice, plain JSON, and the filters in the SQL."""
    import database

    assert metric(DAY1, END) == []
    late = datetime(2026, 12, 28, 23, 30, tzinfo=timezone(timedelta(hours=-5)))  # already the 29th in UTC
    save((late, "page_viewed"), (late, "user_login_failed"), (late, "frontend_error_captured"), call(late, 100))
    queries = []
    sqlalchemy.event.listen(database.get_engine(), "before_cursor_execute", lambda *args: queries.append(args[2]))
    first = metric(DAY1, END)
    assert first and {row["date"] for row in first} == {"2026-12-29"}
    assert metric(DAY1, END) == first
    json.dumps(first, allow_nan=False)
    assert len(queries) == 2
    where = queries[0].split("WHERE")[1]
    assert "event_type IN" in where and "timestamp >=" in where and "timestamp <" in where


class TestEndpoint:
    def test_happy_structure_and_default_period(self, api, headers):  # noqa: F811
        now = datetime.now(timezone.utc)
        save((now - timedelta(days=6), "page_viewed"), (now - timedelta(days=8), "page_viewed"))
        body = api.get("/telemetry/report", headers=headers).json()
        assert set(body) == {"period", "metrics"} and set(body["period"]) == {"from", "to"}
        assert set(body["metrics"]) == {metric.__name__ for metric in METRICS}
        start, end = (datetime.fromisoformat(body["period"][key]) for key in ("from", "to"))
        assert end - start == timedelta(days=7) and abs(end - now) < timedelta(seconds=30)
        assert sum(row["count"] for row in body["metrics"]["events_per_day"]) == 1

    @pytest.mark.parametrize("params, period", [
        ({"start_date": "2026-12-28T00:00:00Z", "end_date": "2026-12-30T00:00:00Z"}, ("2026-12-28T00:00:00+00:00", "2026-12-30T00:00:00+00:00")),
        ({"start_date": "2026-12-28", "end_date": "2026-12-30"}, ("2026-12-28T00:00:00+00:00", "2026-12-30T00:00:00+00:00")),
        ({"start_date": "2026-12-28T00:00:00-05:00", "end_date": "2026-12-30"}, ("2026-12-28T05:00:00+00:00", "2026-12-30T00:00:00+00:00")),
        ({"end_date": "2026-12-30"}, ("2026-12-23T00:00:00+00:00", "2026-12-30T00:00:00+00:00")),
    ])
    def test_edge_ways_to_write_the_period(self, api, headers, params, period):  # noqa: F811
        body = api.get("/telemetry/report", params=params, headers=headers).json()
        assert (body["period"]["from"], body["period"]["to"]) == period

    @pytest.mark.parametrize("params", [
        {"start_date": "yesterday"}, {"start_date": "2026-12-30", "end_date": "2026-12-30"},
        {"start_date": "2026-12-30", "end_date": "2026-12-28"}, {"end_date": "0001-01-02"},
        {"start_date": "0001-01-01T00:00:00+14:00"},
    ])
    def test_failure_wrong_period(self, api, headers, params):  # noqa: F811
        assert api.get("/telemetry/report", params=params, headers=headers).status_code == 422

    def test_failure_without_login_or_database(self, api, headers, monkeypatch):  # noqa: F811
        assert api.get("/telemetry/report").status_code == 401
        monkeypatch.setenv("DATABASE_URL", "")
        assert api.get("/telemetry/report", headers=headers).status_code == 503


class TestCache:
    @pytest.fixture
    def builds(self, monkeypatch):
        """Counts the calculations, with a clock that the test moves."""
        calls, clock = [], {"now": 1000.0}
        monkeypatch.setattr(report, "_build", lambda start, end: calls.append((start, end)) or {"n": len(calls)})
        monkeypatch.setattr(report.time, "monotonic", lambda: clock["now"])
        return calls, clock

    def test_same_period_is_calculated_once_in_60_seconds(self, builds):
        calls, clock = builds
        report.get_report(DAY1, DAY2)
        clock["now"] += 59
        assert report.get_report(DAY1, DAY2) == {"n": 1}
        clock["now"] += 1
        assert report.get_report(DAY1, DAY2) == {"n": 2}

    def test_the_default_period_is_cached_too(self, builds):
        assert report.get_report() == report.get_report() == {"n": 1}

    def test_other_periods_are_separate_and_old_ones_are_forgotten(self, builds):
        calls, clock = builds
        report.get_report(DAY1, DAY2)
        report.get_report(DAY1, END)
        same = report.get_report(DAY1.astimezone(timezone(timedelta(hours=-5))), DAY2)  # same moment, other time zone
        assert (len(calls), same) == (2, {"n": 1})
        clock["now"] += 61
        report.get_report(DAY2, END)
        assert len(report._cache) == 1

    def test_an_error_is_not_cached(self, monkeypatch):
        monkeypatch.setattr(report, "_build", lambda *_: 1 / 0)
        with pytest.raises(ZeroDivisionError):
            report.get_report(DAY1, DAY2)
        assert report._cache == {}
