"""Turns telemetry events into the rows of the Weekly Office & Programme Performance Report.

The four KPIs, as pipelines/nexova-BRIEFING.md (sections 2 and 4) defines them:

- Material Cost per Office/Programme: total_material_cost, sum of quantity x unit_cost
- Kits Delivered: kits_delivered_count, count of outbound_order_created
- Shortage Frequency: shortage_events_count, count of stock_threshold_triggered
- Cost Variance Frequency: cost_variance_events_count, count of kit_cost_variance_detected
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import pandas as pd

RULES_VERSION = "1"  # change it with any rule in here: it is part of the cache key

COUNTS = {
    "outbound_order_created": "kits_delivered_count",
    "stock_threshold_triggered": "shortage_events_count",
    "kit_cost_variance_detected": "cost_variance_events_count",
}
EVENT_TYPES = ["inbound_order_created", *COUNTS]
CURRENCY = {"valencia": "EUR", "miami": "USD"}
KEY = ["office", "programme_id", "week_start"]
COLUMNS = ["id", "event_type", "timestamp", "office", "programme_id", "currency", "quantity", "unit_cost"]


def week_start(timestamps: pd.Series) -> pd.Series:
    """The Monday of each moment, in UTC."""
    return pd.to_datetime(timestamps, utc=True).dt.tz_localize(None).dt.to_period("W-SUN").dt.start_time.dt.date


def _is_valid(events: pd.DataFrame) -> pd.Series:
    """An event that can't be placed or priced is set aside. Its values are never guessed."""
    inbound = events["event_type"] == "inbound_order_created"
    quantity = pd.to_numeric(events["quantity"], errors="coerce")
    unit_cost = pd.to_numeric(events["unit_cost"], errors="coerce")
    return (
        events["office"].isin(CURRENCY)
        & (events["currency"] == events["office"].map(CURRENCY))  # EUR and USD never share a row
        & events["programme_id"].notna() & (events["programme_id"] != "")
        & (~inbound | ((quantity > 0) & (unit_cost >= 0)))
    )


def weekly_performance(events: pd.DataFrame) -> tuple[list[dict[str, Any]], int]:
    """One row per office, programme and ISO week, and the number of events set aside."""
    valid = _is_valid(events)
    rejected = int((~valid).sum())
    df = events[valid].copy()
    if df.empty:
        return [], rejected

    # Real dates before grouping. The week starts on Monday, 00:00 UTC.
    df["week_start"] = week_start(df["timestamp"])

    # Money as decimals: 0.1 + 0.2 must be 0.3. Rounded once, at the end.
    inbound = df["event_type"] == "inbound_order_created"
    df["cost"] = Decimal(0)
    to_decimal = lambda column: df.loc[inbound, column].astype(str).map(Decimal)  # noqa: E731
    df.loc[inbound, "cost"] = to_decimal("quantity") * to_decimal("unit_cost")
    for event_type, column in COUNTS.items():
        df[column] = (df["event_type"] == event_type).astype(int)

    rows = df.groupby(KEY).agg(total_material_cost=("cost", "sum"), **{c: (c, "sum") for c in COUNTS.values()}).reset_index()
    rows["total_material_cost"] = rows["total_material_cost"].map(lambda cost: cost.quantize(Decimal("0.01"), ROUND_HALF_UP))
    rows["currency"] = rows["office"].map(CURRENCY)
    return rows.to_dict(orient="records"), rejected
