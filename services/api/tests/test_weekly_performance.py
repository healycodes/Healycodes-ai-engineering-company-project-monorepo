"""The KPIs of the weekly report (data/process/weekly_performance.py). No database and no Prefect."""

import uuid
from datetime import date
from decimal import Decimal

import pandas as pd
import pytest

import reporting.router  # noqa: F401  (puts data/ on the path)
from process.weekly_performance import COLUMNS, weekly_performance

MONDAY = date(2026, 12, 14)


def event(event_type="inbound_order_created", when="2026-12-16T10:00:00Z", **changes) -> dict:
    return {"id": uuid.uuid4(), "event_type": event_type, "timestamp": when, "office": "valencia",
            "programme_id": "b2b-sales", "currency": "EUR", "quantity": 10, "unit_cost": 12.5, **changes}


def report(*events):
    return weekly_performance(pd.DataFrame(list(events), columns=COLUMNS))


def test_happy_the_four_kpis():
    rows, rejected = report(
        event(), event(quantity=3, unit_cost=0.1), event("outbound_order_created", quantity=10, unit_cost=None),
        event("outbound_order_created", unit_cost=None), event("stock_threshold_triggered", unit_cost=None),
        event("kit_cost_variance_detected"))
    assert rejected == 0
    assert rows == [{
        "office": "valencia", "programme_id": "b2b-sales", "week_start": MONDAY, "total_material_cost": Decimal("125.30"),
        "kits_delivered_count": 2, "shortage_events_count": 1, "cost_variance_events_count": 1, "currency": "EUR"}]


def test_happy_one_row_per_office_programme_and_week():
    rows, _ = report(event(), event(office="miami", currency="USD"), event(programme_id="onboarding"),
                     event(when="2026-12-21T00:00:00Z"))
    assert {(r["office"], r["programme_id"], str(r["week_start"]), r["currency"]) for r in rows} == {
        ("valencia", "b2b-sales", "2026-12-14", "EUR"), ("miami", "b2b-sales", "2026-12-14", "USD"),
        ("valencia", "onboarding", "2026-12-14", "EUR"), ("valencia", "b2b-sales", "2026-12-21", "EUR")}


@pytest.mark.parametrize("when, week", [
    ("2026-12-14T00:00:00Z", "2026-12-14"), ("2026-12-20T23:59:59.999Z", "2026-12-14"),
    ("2026-12-20T20:00:00-05:00", "2026-12-21"),  # Sunday evening in Miami, Monday in UTC
    ("2027-01-01T12:00:00Z", "2026-12-28"),
])
def test_edge_week_starts_on_monday_in_utc(when, week):
    assert str(report(event(when=when))[0][0]["week_start"]) == week


def test_edge_money_is_exact_and_rounded_once():
    assert report(*[event(quantity=1, unit_cost=0.1)] * 3)[0][0]["total_material_cost"] == Decimal("0.30")
    assert report(*[event(quantity=1, unit_cost=0.005)] * 2)[0][0]["total_material_cost"] == Decimal("0.01")


@pytest.mark.parametrize("change", [
    {"office": None}, {"office": "madrid"}, {"programme_id": None}, {"currency": "USD"}, {"quantity": None},
    {"quantity": 0}, {"unit_cost": None}, {"unit_cost": -1}, {"unit_cost": "a lot"},
])
def test_failure_a_wrong_event_is_set_aside_and_counted(change):
    rows, rejected = report(event(), event(**change))
    assert (rejected, len(rows), rows[0]["total_material_cost"]) == (1, 1, Decimal("125.00"))


def test_failure_nothing_to_calculate():
    assert report() == ([], 0)
    assert report(event(office=None)) == ([], 1)
