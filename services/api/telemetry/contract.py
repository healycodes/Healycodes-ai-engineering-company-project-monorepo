"""What each event may contain: the allowlists of docs/telemetry/event-schemas.json.

TelemetryEvent checks the envelope. These classes check `properties`: a missing key, a key
that is not listed or a wrong value makes the event invalid. tests/test_telemetry.py
compares every class with the JSON schemas, so the two can't drift apart.

To add an event: change docs/telemetry/ first, then add its class and its line in EVENTS.
"""

from __future__ import annotations

from typing import Annotated, Literal, NamedTuple, Optional

from pydantic import AfterValidator, BaseModel, ConfigDict, Field


class Properties(BaseModel):
    # strict: "2" is not a number. Values are stored as sent, so they must already be right.
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


def _no_repeats(items: list) -> list:
    if len(set(items)) != len(items):
        raise ValueError("repeated value")
    return items


Id = Annotated[int, Field(ge=1)]
Count = Annotated[int, Field(ge=0)]
Amount = Annotated[float, Field(ge=0)]
Route = Annotated[str, Field(pattern=r"^/[A-Za-z0-9/_{}-]*$", max_length=120)]
Programme = Annotated[str, Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$", max_length=60)]
Office = Literal["valencia", "miami"]
Category = Literal["training_kit", "certification", "onboarding_equipment"]
Currency = Literal["EUR", "USD"]
Method = Literal["GET", "POST", "PUT", "PATCH", "DELETE"]
Form = Literal["inbound_order", "outbound_order", "incident", "supplier", "register", "profile"]
FieldName = Annotated[str, Field(pattern=r"^[a-z_]+$", max_length=40)]
Filter = Literal["id", "email", "status", "seniority", "availability", "skills", "sort"]


# ------------------------------------------------------------------ inventory

class Material(Properties):
    """The dimensions of the BRIEFING, in every inventory event."""

    office: Office
    product_id: Id
    product_category: Category
    programme_id: Programme
    quantity: Id
    currency: Currency


class InboundOrderCreated(Material):
    order_id: Id
    unit_cost: Amount


class OutboundOrderCreated(Material):
    order_id: Id
    exit_type: Literal["allocation", "consumption"]


class StockThresholdTriggered(Material):
    quantity: Count  # what is left, so it can be 0
    minimum_stock: Id


class DirectStockEditRejected(Properties):
    """Everything can be null: the attempt can name an asset that doesn't exist."""

    office: Optional[Office]
    product_id: Optional[Id]
    product_category: Optional[Category]
    programme_id: Optional[Programme]
    quantity: Optional[int]
    currency: Optional[Currency]
    method: Method
    status: Literal[405, 422]


class KitCostVarianceDetected(Material):
    order_id: Id
    unit_cost: Amount
    previous_unit_cost: Amount
    variance_pct: float


class OutboundOrderRejected(Material):
    available: Count
    warning_shown: bool


# ------------------------------------------------------------------ other flows

class FormValidationFailed(Properties):
    form: Form
    fields: Annotated[list[FieldName], Field(min_length=1, max_length=12), AfterValidator(_no_repeats)]
    error_source: Literal["browser", "api"]
    product_id: Id = None  # the only optional key of the plan: may be missing, never null


class FormAbandoned(Properties):
    form: Form
    fields_completed: Count
    seconds_open: Count
    had_error: bool


class SupplierRateChanged(Properties):
    supplier_id: Id
    change_pct: float


class SupplierStatusChanged(Properties):
    supplier_id: Id
    new_status: Literal["active", "suspended"]


class IncidentStatusChanged(Properties):
    incident_id: Id
    from_status: Literal["open", "in_progress"]
    to_status: Literal["in_progress", "resolved", "discarded"]
    category: Literal["technical_failure", "process_error", "client_complaint", "candidate_issue",
                      "staff_issue", "sla_breach", "data_quality", "other"]
    branch: Literal["central", "valencia_operations", "miami_office", "remote"]
    hours_in_previous_status: Amount


class IncidentFileAnalyzed(Properties):
    outcome: Literal["analyzed", "rejected"]
    total_records: Count
    invalid_records: Count
    duration_ms: Count


class CandidateSearchPerformed(Properties):
    filters_used: Annotated[list[Filter], AfterValidator(_no_repeats)]
    results_count: Count


# ------------------------------------------------------------------ authentication

class UserLoginSucceeded(Properties):
    after_expiry: bool


class UserLoginFailed(Properties):
    reason: Literal["invalid_credentials", "account_disabled", "invalid_format", "network_error", "server_error"]
    attempt: Id


class SessionExpired(Properties):
    route: Route
    had_unsaved_form: bool


class UserRegistered(Properties):
    profile_completed: bool


class PasswordResetRequested(Properties):
    pass


class PasswordResetFailed(Properties):
    reason: Literal["expired", "already_used", "invalid"]


class PermissionDenied(Properties):
    endpoint: Route
    method: Method


# ------------------------------------------------------------------ technical

class ApiLatencyRecorded(Properties):
    endpoint: Route
    method: Method
    status: Annotated[int, Field(ge=100, le=599)]
    duration_ms: Count
    sample_rate: Annotated[float, Field(ge=0, le=1)]


class WebVitalRecorded(Properties):
    route: Route
    metric: Literal["LCP", "INP", "CLS", "TTFB", "FCP"]
    value: Amount
    rating: Literal["good", "needs-improvement", "poor"]


class FrontendErrorCaptured(Properties):
    route: Route
    error_name: Annotated[str, Field(pattern=r"^[A-Za-z]+$", max_length=60)]
    fingerprint: Annotated[str, Field(pattern=r"^[0-9a-f]{12}$")]
    source: Annotated[str, Field(max_length=160)]
    kind: Literal["error", "unhandled_rejection", "error_boundary"]


class ApiRequestFailed(Properties):
    endpoint: Route
    method: Method
    status: Optional[Annotated[int, Field(ge=500, le=599)]]
    duration_ms: Count


class PageViewed(Properties):
    route: Route
    previous_route: Optional[Route]


class TelemetryBatchDropped(Properties):
    events_lost: Id
    reason: Literal["network_error", "http_error"]


# ------------------------------------------------------------------ level and value of each event

class Rule(NamedTuple):
    properties: type[Properties]
    level: Literal["info", "warn", "error"] = "info"
    value: str | None = None  # the property copied to the `value` column


EVENTS: dict[str, Rule] = {
    "inbound_order_created": Rule(InboundOrderCreated, "info", "quantity"),
    "outbound_order_created": Rule(OutboundOrderCreated, "info", "quantity"),
    "stock_threshold_triggered": Rule(StockThresholdTriggered, "warn", "quantity"),
    "direct_stock_edit_rejected": Rule(DirectStockEditRejected, "warn"),
    "kit_cost_variance_detected": Rule(KitCostVarianceDetected, "warn", "variance_pct"),
    "outbound_order_rejected": Rule(OutboundOrderRejected, "warn", "quantity"),
    "form_validation_failed": Rule(FormValidationFailed),
    "form_abandoned": Rule(FormAbandoned, "info", "seconds_open"),
    "supplier_rate_changed": Rule(SupplierRateChanged, "info", "change_pct"),
    "supplier_status_changed": Rule(SupplierStatusChanged),
    "incident_status_changed": Rule(IncidentStatusChanged, "info", "hours_in_previous_status"),
    "incident_file_analyzed": Rule(IncidentFileAnalyzed, "info", "invalid_records"),
    "candidate_search_performed": Rule(CandidateSearchPerformed, "info", "results_count"),
    "user_login_succeeded": Rule(UserLoginSucceeded),
    "user_login_failed": Rule(UserLoginFailed, "warn"),
    "session_expired": Rule(SessionExpired),
    "user_registered": Rule(UserRegistered),
    "password_reset_requested": Rule(PasswordResetRequested),
    "password_reset_failed": Rule(PasswordResetFailed, "warn"),
    "permission_denied": Rule(PermissionDenied, "warn"),
    "api_latency_recorded": Rule(ApiLatencyRecorded, "info", "duration_ms"),
    "web_vital_recorded": Rule(WebVitalRecorded, "info", "value"),
    "frontend_error_captured": Rule(FrontendErrorCaptured, "error"),
    "api_request_failed": Rule(ApiRequestFailed, "error"),
    "page_viewed": Rule(PageViewed),
    "telemetry_batch_dropped": Rule(TelemetryBatchDropped, "warn", "events_lost"),
}
