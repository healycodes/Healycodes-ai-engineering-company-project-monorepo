"""Turns telemetry events into the rows of the Weekly Office & Programme Performance Report.

One function per KPI of pipelines/nexova-BRIEFING.md (sections 2 and 4). Plain Pandas: no
database and no Prefect, so each one can be tested with a few events in memory.
"""

from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

import pandas as pd

RULES_VERSION = "2"  # change it with any rule in here: it is part of the cache key

EVENT_TYPES = ["inbound_order_created", "outbound_order_created", "stock_threshold_triggered", "kit_cost_variance_detected"]
CURRENCY = {"valencia": "EUR", "miami": "USD"}
KEY = ["office", "programme_id", "week_start"]
COLUMNS = ["id", "event_type", "timestamp", "office", "programme_id", "currency", "quantity", "unit_cost"]


def week_start(timestamps: pd.Series) -> pd.Series:
    """The Monday of each moment, in UTC."""
    return pd.to_datetime(timestamps, utc=True).dt.tz_localize(None).dt.to_period("W-SUN").dt.start_time.dt.date


def _number(column: pd.Series) -> pd.Series:
    """Numbers only. True and "12" are not amounts, even if Python can read them as one."""
    is_number = column.map(lambda value: isinstance(value, (int, float, Decimal)) and not isinstance(value, bool))
    return pd.to_numeric(column.where(is_number), errors="coerce")


def valid_events(events: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    """The events that can be placed and priced, with their week, and how many were set aside.

    A wrong event is never repaired by guessing: it is counted, and the run says so.
    """
    inbound = events["event_type"] == "inbound_order_created"
    valid = (
        events["event_type"].isin(EVENT_TYPES)
        & pd.to_datetime(events["timestamp"], utc=True, errors="coerce", format="ISO8601").notna()
        & events["office"].isin(CURRENCY)
        & (events["currency"] == events["office"].map(CURRENCY))  # EUR and USD never share a row
        & events["programme_id"].map(lambda programme: isinstance(programme, str) and programme != "").astype(bool)
        & (~inbound | ((_number(events["quantity"]) > 0) & (_number(events["unit_cost"]) >= 0)))
    )
    kept = events[valid].copy()
    kept["week_start"] = week_start(kept["timestamp"]) if len(kept) else None
    return kept, int((~valid).sum())


def material_cost(events: pd.DataFrame) -> pd.DataFrame:
    """Material Cost per Office/Programme: the sum of quantity x unit_cost of inbound_order_created.

    Money as decimals (0.1 + 0.2 must be 0.3), rounded to cents once, at the end.
    """
    inbound = events[events["event_type"] == "inbound_order_created"]
    cost = inbound["quantity"].astype(str).map(Decimal) * inbound["unit_cost"].astype(str).map(Decimal)
    total = inbound.assign(total_material_cost=cost).groupby(KEY)["total_material_cost"].sum()
    return total.map(lambda amount: amount.quantize(Decimal("0.01"), ROUND_HALF_UP)).reset_index()


def _count(events: pd.DataFrame, event_type: str, name: str) -> pd.DataFrame:
    return events[events["event_type"] == event_type].groupby(KEY)["id"].count().rename(name).reset_index()


def kits_delivered(events: pd.DataFrame) -> pd.DataFrame:
    """Kits Delivered: the count of outbound_order_created."""
    return _count(events, "outbound_order_created", "kits_delivered_count")


def shortage_frequency(events: pd.DataFrame) -> pd.DataFrame:
    """Shortage Frequency: the count of stock_threshold_triggered."""
    return _count(events, "stock_threshold_triggered", "shortage_events_count")


def cost_variance_frequency(events: pd.DataFrame) -> pd.DataFrame:
    """Cost Variance Frequency: the count of kit_cost_variance_detected."""
    return _count(events, "kit_cost_variance_detected", "cost_variance_events_count")


def weekly_rows(cost: pd.DataFrame, kits: pd.DataFrame, shortages: pd.DataFrame, variances: pd.DataFrame) -> list[dict[str, Any]]:
    """The four KPIs side by side: one row per office, programme and week, with 0 where there was nothing."""
    tables = [table.set_index(KEY) for table in (cost, kits, shortages, variances) if len(table)]
    if not tables:
        return []
    rows = pd.concat(tables, axis=1).sort_index().reset_index()
    for name in ("total_material_cost", "kits_delivered_count", "shortage_events_count", "cost_variance_events_count"):
        zero = Decimal("0.00") if name == "total_material_cost" else 0
        values = rows[name] if name in rows else pd.Series(zero, index=rows.index)
        rows[name] = values.where(values.notna(), zero)
        if name != "total_material_cost":
            rows[name] = rows[name].astype(int)
    rows["currency"] = rows["office"].map(CURRENCY)
    return rows.to_dict(orient="records")
