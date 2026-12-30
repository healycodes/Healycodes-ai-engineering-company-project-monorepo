"""Unit tests of the KPI tasks in data/pipelines/pipeline.py.

From the repository root, in the API's environment:

    python -m pytest tests/pipelines/test_pipeline.py
    uv run --project services/api python -m pytest tests/pipelines/test_pipeline.py    # without activating it

No database, no network and no Prefect server: each task is called as a plain function (.fn) with a
few events in memory, shaped like the ones in telemetry_events. The definition of each KPI is in
data/pipelines/nexova-BRIEFING.md, sections 2 and 4. The tests of the whole pipeline on PostgreSQL
are in services/api/tests/test_weekly_pipeline.py.
"""

import sys
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data"))

from pipelines import pipeline  # noqa: E402
from process.weekly_performance import COLUMNS  # noqa: E402

WEEK = date(2026, 12, 14)  # a Monday
VALENCIA_SALES = ("valencia", "b2b-sales", WEEK)


@pytest.fixture(autouse=True)
def no_database(monkeypatch):
    """A task that tried to open a connection would fail here."""
    def refuse():
        raise AssertionError("These tests must not use a database.")

    monkeypatch.setattr(pipeline, "get_engine", refuse)
    monkeypatch.setattr(pipeline.runs, "get_engine", refuse)


def event(event_type="inbound_order_created", when="2026-12-16T10:00:00Z", **changes) -> dict:
    return {"id": uuid.uuid4(), "event_type": event_type, "timestamp": when, "office": "valencia",
            "programme_id": "b2b-sales", "currency": "EUR", "quantity": 10, "unit_cost": 12.5, **changes}


def outbound(**changes) -> dict:
    return event("outbound_order_created", **{"unit_cost": None, **changes})


def valid(*events) -> pd.DataFrame:
    kept, rejected = pipeline.set_aside_invalid_events.fn(pd.DataFrame(list(events), columns=COLUMNS))
    assert rejected == 0
    return kept


def values(table: pd.DataFrame, column: str) -> dict:
    return {(r["office"], r["programme_id"], r["week_start"]): r[column] for r in table.to_dict(orient="records")}


def rows_of(*events) -> list[dict]:
    """The transformation of the pipeline, task by task."""
    kept = valid(*events)
    return pipeline.weekly_kpi_rows.fn(
        cost=pipeline.material_cost_per_office_programme.fn(kept), kits=pipeline.kits_delivered.fn(kept),
        shortages=pipeline.shortage_frequency.fn(kept), variances=pipeline.cost_variance_frequency.fn(kept))


class TestMaterialCostPerOfficeProgramme:
    def test_matches_the_briefing_for_a_calculation_made_by_hand(self):
        # 40 kits at 21.50 = 860.00, 25 at 14.02 = 350.50, 10 at 3.00 = 30.00. Total: 1,240.50 EUR.
        events = valid(event(quantity=40, unit_cost=21.5), event(quantity=25, unit_cost=14.02), event(quantity=10, unit_cost=3))
        assert values(pipeline.material_cost_per_office_programme.fn(events), "total_material_cost") == {
            VALENCIA_SALES: Decimal("1240.50")}

    def test_only_inbound_orders_cost_money(self):
        events = valid(event(), outbound(quantity=99), event("kit_cost_variance_detected", unit_cost=500))
        assert values(pipeline.material_cost_per_office_programme.fn(events), "total_material_cost") == {
            VALENCIA_SALES: Decimal("125.00")}

    def test_offices_are_never_added_together(self):
        events = valid(event(), event(office="miami", currency="USD"))
        assert values(pipeline.material_cost_per_office_programme.fn(events), "total_material_cost") == {
            VALENCIA_SALES: Decimal("125.00"), ("miami", "b2b-sales", WEEK): Decimal("125.00")}

    def test_money_is_exact_and_rounded_once(self):
        cents = valid(*[event(quantity=1, unit_cost=0.1)] * 3)
        assert values(pipeline.material_cost_per_office_programme.fn(cents), "total_material_cost") == {VALENCIA_SALES: Decimal("0.30")}
        halves = valid(*[event(quantity=1, unit_cost=0.005)] * 2)
        assert values(pipeline.material_cost_per_office_programme.fn(halves), "total_material_cost") == {VALENCIA_SALES: Decimal("0.01")}


class TestKitsDelivered:
    def test_counts_deliveries_and_not_units(self):
        # The BRIEFING: "count of outbound_order_created". One delivery of 10 kits is one.
        events = valid(outbound(quantity=10), outbound(quantity=1), event())
        assert values(pipeline.kits_delivered.fn(events), "kits_delivered_count") == {VALENCIA_SALES: 2}


class TestShortageFrequency:
    def test_counts_each_time_stock_ran_below_the_minimum(self):
        low = lambda **changes: event("stock_threshold_triggered", unit_cost=None, quantity=0, **changes)  # noqa: E731
        events = valid(low(), low(), low(programme_id="onboarding"), outbound())
        assert values(pipeline.shortage_frequency.fn(events), "shortage_events_count") == {
            VALENCIA_SALES: 2, ("valencia", "onboarding", WEEK): 1}


class TestCostVarianceFrequency:
    def test_counts_each_abnormal_price(self):
        events = valid(event("kit_cost_variance_detected"), event())
        assert values(pipeline.cost_variance_frequency.fn(events), "cost_variance_events_count") == {VALENCIA_SALES: 1}


class TestWeeklyKpiRows:
    def test_one_row_with_the_four_kpis(self):
        assert rows_of(event(), outbound(), outbound(), event("stock_threshold_triggered"), event("kit_cost_variance_detected")) == [{
            "office": "valencia", "programme_id": "b2b-sales", "week_start": WEEK, "total_material_cost": Decimal("125.00"),
            "kits_delivered_count": 2, "shortage_events_count": 1, "cost_variance_events_count": 1, "currency": "EUR"}]

    def test_a_kpi_without_events_is_zero_and_the_row_stays(self):
        [cost_only, kits_only] = rows_of(event(), outbound(office="miami", currency="USD"))[::-1]
        assert (cost_only["office"], cost_only["kits_delivered_count"]) == ("valencia", 0)
        assert (kits_only["office"], kits_only["total_material_cost"], kits_only["currency"]) == ("miami", Decimal("0.00"), "USD")

    @pytest.mark.parametrize("when, week", [
        ("2026-12-14T00:00:00Z", "2026-12-14"), ("2026-12-20T23:59:59.999Z", "2026-12-14"),
        ("2026-12-20T20:00:00-05:00", "2026-12-21"),  # Sunday evening in Miami, Monday in UTC
        ("2027-01-01T12:00:00Z", "2026-12-28"),
    ])
    def test_the_week_starts_on_monday_in_utc(self, when, week):
        assert str(rows_of(event(when=when))[0]["week_start"]) == week

    def test_a_quiet_week_has_no_rows(self):
        assert rows_of() == []


class TestSetAsideInvalidEvents:
    @pytest.mark.parametrize("change", [
        {"office": None}, {"office": "madrid"}, {"office": 7}, {"programme_id": None}, {"programme_id": ""}, {"programme_id": 3},
        {"currency": None}, {"currency": "USD"}, {"quantity": None}, {"quantity": 0}, {"quantity": "10"}, {"quantity": True},
        {"unit_cost": None}, {"unit_cost": -1}, {"unit_cost": "a lot"}, {"when": None}, {"when": "yesterday"}, {"event_type": "page_viewed"},
    ], ids=str)
    def test_a_malformed_event_is_counted_and_never_guessed(self, change):
        events = pd.DataFrame([event(), event(**change)], columns=COLUMNS)
        kept, rejected = pipeline.set_aside_invalid_events.fn(events)
        assert (len(kept), rejected) == (1, 1)
        assert values(pipeline.material_cost_per_office_programme.fn(kept), "total_material_cost") == {VALENCIA_SALES: Decimal("125.00")}

    def test_a_delivery_needs_no_cost(self):
        assert len(valid(outbound())) == 1

    def test_nothing_valid_is_not_an_error(self):
        kept, rejected = pipeline.set_aside_invalid_events.fn(pd.DataFrame([event(office=None)], columns=COLUMNS))
        assert (len(kept), rejected) == (0, 1)
        assert pipeline.material_cost_per_office_programme.fn(kept).empty


def test_cache_key_changes_with_a_new_event_and_with_the_kpi():
    class Context:
        def __init__(self, task):
            self.task = task

    cost, kits = Context(pipeline.material_cost_per_office_programme), Context(pipeline.kits_delivered)
    first = event()
    one, two = valid(first), valid(first, event())
    key = pipeline.events_cache_key
    assert key(cost, {"events": one}) == key(cost, {"events": one.copy()})
    assert len({key(cost, {"events": one}), key(cost, {"events": two}), key(kits, {"events": one})}) == 3
